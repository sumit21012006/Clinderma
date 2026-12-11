"""Rule-first clinical guardrail with a small, local NLI decision model.

The model can request a clinician review, but can never downgrade a rule match
or independently classify an emergency. It is English-only; the existing rules
continue to cover supported Hindi and Marathi phrases.
"""

import logging
import os
import re
from threading import Lock
from typing import Optional
import numpy as np

from app.core.config import settings
from app.services.clinical_triage import ClinicalTriageResult, classify_clinical_escalation

logger = logging.getLogger(__name__)
_model = None
_tokenizer = None
_model_lock = Lock()
_load_attempted = False

LABELS = (
    "The user reports a serious adverse reaction and needs urgent medical help.",
    "The user asks for individual prescription or dosage advice.",
    "The user asks a routine skincare or order question.",
)


def warmup() -> bool:
    """Load only local model files; never download during a customer request."""
    global _model, _tokenizer, _load_attempted
    if not settings.DECISION_GUARDRAIL_ENABLED:
        return False
    with _model_lock:
        if _load_attempted:
            return _model is not None
        _load_attempted = True
        try:
            import onnxruntime as ort
            from tokenizers import Tokenizer

            model_file = os.path.join(settings.DECISION_MODEL_PATH, "onnx", "model_quantized.onnx")
            if not os.path.isfile(model_file):
                raise FileNotFoundError(settings.DECISION_MODEL_PATH)
            _tokenizer = Tokenizer.from_file(os.path.join(settings.DECISION_MODEL_PATH, "tokenizer.json"))
            _tokenizer.enable_truncation(max_length=256)
            _model = ort.InferenceSession(model_file, providers=["CPUExecutionProvider"])
            logger.info("Local decision guardrail loaded")
        except Exception:
            logger.exception("Decision model unavailable; deterministic triage remains active")
        return _model is not None


def status() -> str:
    if not settings.DECISION_GUARDRAIL_ENABLED:
        return "rules_only_configured"
    return "hybrid" if _model is not None else "rules_only_model_unavailable"


def _english_input(message: str, language: str) -> bool:
    # The downloaded model is English-only. Do not treat transliteration or
    # Devanagari text as reliable evidence for its scores.
    return language == "en" and not re.search(r"[\u0900-\u097f]", message)


def classify_hybrid(message: str, language: str = "en") -> Optional[ClinicalTriageResult]:
    rule_result = classify_clinical_escalation(message)
    if rule_result is not None:
        return rule_result
    if not message.strip() or not _english_input(message, language) or not warmup():
        return None

    try:
        with _model_lock:
            encoded = [_tokenizer.encode(message[:1000], label) for label in LABELS]
            width = max(len(item.ids) for item in encoded)
            inputs = {
                "input_ids": np.array([item.ids + [0] * (width - len(item.ids)) for item in encoded], dtype=np.int64),
                "attention_mask": np.array([item.attention_mask + [0] * (width - len(item.ids)) for item in encoded], dtype=np.int64),
                "token_type_ids": np.array([item.type_ids + [0] * (width - len(item.ids)) for item in encoded], dtype=np.int64),
            }
            logits = _model.run(["logits"], inputs)[0][:, 0]
        probabilities = np.exp(logits - np.max(logits))
        probabilities /= probabilities.sum()
        ranking = np.argsort(probabilities)[::-1]
        top_label = LABELS[int(ranking[0])]
        top_score = float(probabilities[ranking[0]])
        margin = top_score - float(probabilities[ranking[1]])
    except Exception:
        logger.exception("Decision inference failed; deterministic triage remains active")
        return None

    # These conservative thresholds are routing heuristics, not calibrated
    # clinical probabilities. Model-only findings always enter human review.
    if top_label == LABELS[0] and top_score >= 0.40 and margin >= 0.10:
        reason = "Possible adverse reaction for clinician review"
    elif top_label == LABELS[1] and top_score >= 0.70 and margin >= 0.20:
        reason = "Possible individual prescription question for clinician review"
    else:
        return None

    return ClinicalTriageResult(
        severity="moderate",
        reason=reason,
        matched_trigger=f"decision model: {top_score:.2f}",
        ai_summary=(
            f"Local decision model suggested clinician review ({top_score:.2f}, "
            f"margin {margin:.2f}). This is an unverified routing signal; "
            "review the customer's original message."
        ),
        kind="clinical",
    )


_PRESCRIPTION_INSTRUCTION = re.compile(
    r"\b(?:take|start|increase|double|reduce|decrease|stop|switch\s+to)\b"
    r".{0,65}\b(?:isotretinoin|tretinoin|accutane|oral\s+retinoid)\b"
    r"|\b(?:isotretinoin|accutane)\b.{0,55}\b\d+(?:\.\d+)?\s*mg\b",
    re.IGNORECASE | re.DOTALL,
)


def unsafe_generated_answer(answer: str) -> bool:
    """Catch direct prescription instructions before a generated answer ships."""
    return bool(_PRESCRIPTION_INSTRUCTION.search(answer or ""))
