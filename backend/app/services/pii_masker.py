"""
Clinderma — Outbound PII Masking Service

Scrubs personally identifiable information (Indian/international phone numbers,
emails, Aadhaar/PAN IDs, order IDs, and captured/introduced customer names)
before any text is sent to external embedding or LLM APIs (Gemini / Groq).

Local database records (transcripts, leads, handoffs) remain unmasked so
authorised Clinderma Skin Coaches and doctors can follow up with patients.
"""

import re
from typing import Dict, Iterable, List, Optional

# 10-digit Indian mobile numbers (with optional +91 / 0 and spaces/hyphens),
# plus explicit +<country> international numbers of 8-14 digits.
_INDIAN_PHONE_RE = re.compile(
    r"(?<!\d)(?:(?:\+91|91|0)[\s\-]?)?[6-9]\d{4}[\s\-]?\d{5}(?!\d)"
)
_INTL_PHONE_RE = re.compile(
    r"(?<!\d)\+\d{1,3}[\s\-]?(?:\d[\s\-]?){7,13}\d(?!\d)"
)
_EMAIL_RE = re.compile(
    r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"
)
# Aadhaar (12 digits grouped as 4-4-4 or 4 4 4) and PAN (ABCDE1234F)
_AADHAAR_RE = re.compile(r"(?<!\d)\d{4}[\s\-]\d{4}[\s\-]\d{4}(?!\d)")
_PAN_RE = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
_ORDER_ID_RE = re.compile(r"\bCLIN-\d{3,}\b", re.IGNORECASE)

# Explicit name-introduction phrases (safe against clinical phrases like "I am pregnant")
_NAME_INTRO_RE = re.compile(
    r"\b(my\s+name\s+is|myself|name\s*[:=\-])\s+([A-Za-z]{2,24}(?:\s+[A-Za-z]{2,24})?)",
    re.IGNORECASE,
)

_NON_NAME_WORDS = {
    "acne", "pimple", "pimples", "skin", "oily", "dry", "sensitive", "pregnant",
    "breastfeeding", "having", "getting", "using", "feeling", "worried", "concerned",
    "looking", "trying", "starting", "suffering", "allergic", "itching", "redness",
    "melasma", "pigmentation", "scars", "rosacea", "please", "doctor", "coach",
    "clinderma", "anonymous", "visitor", "web", "user", "unknown", "help", "thanks",
}


def mask_pii(text: str, known_names: Optional[Iterable[str]] = None) -> str:
    """Return a copy of `text` with PII tokens replaced by safe placeholders."""
    if not text:
        return text

    masked = text
    masked = _EMAIL_RE.sub("[EMAIL]", masked)
    masked = _AADHAAR_RE.sub("[ID_NUMBER]", masked)
    masked = _PAN_RE.sub("[ID_NUMBER]", masked)
    masked = _ORDER_ID_RE.sub("[ORDER_ID]", masked)
    masked = _INTL_PHONE_RE.sub("[PHONE]", masked)
    masked = _INDIAN_PHONE_RE.sub("[PHONE]", masked)

    def _replace_intro(match: re.Match) -> str:
        prefix = match.group(1)
        candidate = match.group(2).strip()
        words = [w.lower() for w in candidate.split()]
        if any(w in _NON_NAME_WORDS for w in words):
            return match.group(0)
        return f"{prefix} [NAME]"

    masked = _NAME_INTRO_RE.sub(_replace_intro, masked)

    if known_names:
        for raw_name in known_names:
            name = (raw_name or "").strip()
            if len(name) < 3:
                continue
            parts = [p for p in name.split() if len(p) >= 3 and p.lower() not in _NON_NAME_WORDS]
            if not parts:
                continue
            # Mask full name first, then individual multi-char tokens
            candidates = [name] + (parts if len(parts) > 1 else [])
            for token in candidates:
                pattern = re.compile(rf"\b{re.escape(token)}\b", re.IGNORECASE)
                masked = pattern.sub("[NAME]", masked)

    return masked


def mask_history(
    history: Optional[List[Dict[str, str]]],
    known_names: Optional[Iterable[str]] = None,
) -> List[Dict[str, str]]:
    """Return a masked copy of conversation history turns without mutating originals."""
    if not history:
        return []
    names_list = list(known_names) if known_names else []
    sanitized: List[Dict[str, str]] = []
    for turn in history:
        copied = dict(turn)
        copied["message"] = mask_pii(turn.get("message", ""), known_names=names_list)
        sanitized.append(copied)
    return sanitized
