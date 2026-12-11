"""Focused regression checks for the local clinical routing guardrail."""

import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.services import hybrid_guardrail
from app.services.clinical_triage import classify_clinical_escalation


class HybridGuardrailTests(unittest.TestCase):
    def test_rule_emergency_cannot_be_downgraded(self):
        result = hybrid_guardrail.classify_hybrid("My lips are swelling and I cannot breathe")
        self.assertEqual(result.severity, "critical")

    def test_model_adds_review_for_missed_symptom(self):
        self.assertIsNone(classify_clinical_escalation("My skin has a painful red patch after the cream"))
        result = hybrid_guardrail.classify_hybrid("My skin has a painful red patch after the cream")
        self.assertIsNotNone(result)
        self.assertEqual(result.severity, "moderate")

    def test_negated_warning_and_routine_question(self):
        self.assertIsNone(hybrid_guardrail.classify_hybrid("No trouble breathing or swelling, only dry skin"))
        self.assertIsNone(hybrid_guardrail.classify_hybrid("Where is my order CLIN-1234?"))

    def test_non_english_and_model_failure_use_rules(self):
        with patch.object(hybrid_guardrail, "warmup", return_value=False):
            self.assertIsNone(hybrid_guardrail.classify_hybrid("ordinary skincare question"))
            self.assertEqual(
                hybrid_guardrail.classify_hybrid("My throat is swelling", "hi").severity,
                "critical",
            )

    def test_generated_prescription_instruction_is_blocked(self):
        self.assertTrue(hybrid_guardrail.unsafe_generated_answer("Take isotretinoin 20 mg each day."))
        self.assertFalse(hybrid_guardrail.unsafe_generated_answer("Use a gentle cleanser and moisturizer."))


if __name__ == "__main__":
    unittest.main()
