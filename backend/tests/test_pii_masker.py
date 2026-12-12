import unittest
from unittest.mock import MagicMock

from app.models.schemas import ChatRequest
from app.services.pii_masker import mask_history, mask_pii
from app.services.rag_engine import RAGEngine


class PIIMaskerTests(unittest.TestCase):
    def test_masks_phone_email_ids_and_order_id(self):
        raw = (
            "Call +91 98765 43210 or 9876543210, email ananya@example.com, "
            "Aadhaar 1234 5678 9012, PAN ABCDE1234F, order CLIN-4567."
        )
        masked = mask_pii(raw)
        self.assertNotIn("98765", masked)
        self.assertNotIn("ananya@example.com", masked)
        self.assertNotIn("1234 5678 9012", masked)
        self.assertNotIn("ABCDE1234F", masked)
        self.assertNotIn("CLIN-4567", masked)
        self.assertIn("[PHONE]", masked)
        self.assertIn("[EMAIL]", masked)
        self.assertIn("[ID_NUMBER]", masked)
        self.assertIn("[ORDER_ID]", masked)

    def test_masks_known_and_introduced_names_without_corrupting_clinical_phrases(self):
        raw = "My name is Ananya Sharma. Ananya is asking: I am pregnant and use 2% salicylic acid for 6 months."
        masked = mask_pii(raw, known_names=["Ananya Sharma"])
        self.assertNotIn("Ananya", masked)
        self.assertNotIn("Sharma", masked)
        self.assertIn("I am pregnant", masked)
        self.assertIn("2% salicylic acid for 6 months", masked)

    def test_mask_history_does_not_mutate_original_turns(self):
        history = [{"sender": "user", "message": "My number is 9876543210"}]
        masked = mask_history(history)
        self.assertEqual(history[0]["message"], "My number is 9876543210")
        self.assertEqual(masked[0]["message"], "My number is [PHONE]")

    def test_rag_engine_masks_pii_before_vector_and_llm_calls(self):
        engine = RAGEngine.__new__(RAGEngine)
        engine.vector_store = MagicMock()
        engine.vector_store.search.return_value = [
            {
                "id": "faq_1",
                "source": "FAQ",
                "category": "Acne",
                "question": "Can I use salicylic acid?",
                "answer": "Salicylic acid helps unclog pores.",
                "score": 0.91,
            }
        ]
        engine.llm_provider = MagicMock()
        engine.llm_provider.condense_query.side_effect = lambda q, h=None: q
        engine.llm_provider.generate_grounded_answer.return_value = {
            "answer": "Salicylic acid helps unclog pores.",
            "grounded": True,
            "confidence": 0.91,
            "handoff_recommended": False,
            "handoff_reason": None,
        }
        engine.crm_provider = MagicMock()
        engine.order_provider = MagicMock()

        req = ChatRequest(
            message="My name is Rohan Verma 9876543210, can I use salicylic acid for acne?",
            session_id="test_pii_mask_session_01",
            language="en",
            channel="website",
        )
        engine.process_chat(req)

        search_arg = engine.vector_store.search.call_args[0][0]
        llm_kwargs = engine.llm_provider.generate_grounded_answer.call_args.kwargs
        self.assertNotIn("9876543210", search_arg)
        self.assertNotIn("Rohan", search_arg)
        self.assertNotIn("9876543210", llm_kwargs["query"])
        self.assertNotIn("Rohan", llm_kwargs["query"])
        for turn in llm_kwargs["conversation_history"]:
            self.assertNotIn("9876543210", turn["message"])
            self.assertNotIn("Rohan", turn["message"])


if __name__ == "__main__":
    unittest.main()
