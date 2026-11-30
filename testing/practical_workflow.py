"""Regression checks for the API-independent and human-reviewed CLI paths."""
from contextlib import redirect_stdout
from io import StringIO
from unittest import TestCase, main
from unittest.mock import patch

import inference
from llm import translator
from logic import verification_pipeline as pipeline


DRAFT = {
    "logic_type": "PL",
    "status": "success",
    "verification_ready": True,
    "premises": ["L -> A", "L"],
    "conclusion": "A",
    "propositions": {"L": "Light is on", "A": "Alarm sounds"},
}


class PracticalWorkflowTests(TestCase):
    def test_novel_offline_problems_skip_provider(self):
        with patch.object(translator, "call_groq") as provider:
            pl = pipeline.process_formulas("PL", ["M -> N", "N"], "M")
            fol = pipeline.process_formulas(
                "FOL", ["forall x (Bird(x) -> Animal(x))", "Bird(Tweety)"],
                "Animal(Tweety)",
            )
        provider.assert_not_called()
        self.assertEqual(pl["formula_source"], "manual")
        self.assertEqual(pl["verification"]["model"], {"M": False, "N": True})
        self.assertEqual(fol["verification"]["status"], "ENTAILED")

    def test_invalid_formula_produces_no_verdict(self):
        result = pipeline.process_formulas("PL", ["A ->"], "A")
        self.assertEqual(result["status"], "INVALID_FORMULAS")
        self.assertNotIn("verification", result)

    def test_manual_equality_input_never_receives_a_fol_verdict(self):
        result = pipeline.process_formulas(
            "FOL", ["A = B", "P(A)"], "P(B)"
        )
        self.assertEqual(result["status"], "INVALID_FORMULAS")
        self.assertIn("Equality is not supported", result["reason"])
        self.assertNotIn("verification", result)

    def test_undetermined_claim_returns_independently_valid_counterexample(self):
        result = pipeline.process_formulas("PL", ["A -> L", "L"], "A")
        verification = result["verification"]
        self.assertEqual(verification["status"], "UNKNOWN")

        model = verification["model"]
        self.assertIn("A", model)
        self.assertIn("L", model)
        self.assertTrue((not model["A"]) or model["L"])
        self.assertTrue(model["L"])
        self.assertFalse(model["A"])

    def test_denying_antecedent_does_not_prove_negated_consequent(self):
        result = pipeline.process_formulas("PL", ["A -> L", "!A"], "!L")
        verification = result["verification"]
        self.assertEqual(verification["status"], "UNKNOWN")

        model = verification["model"]
        self.assertFalse(model["A"])
        self.assertTrue(model["L"])

    def test_review_cancels_instead_of_verifying_a_wrong_draft(self):
        with patch.object(pipeline, "translate_to_logic", return_value=DRAFT):
            with patch.object(pipeline, "run_verification") as verify:
                result = pipeline.process_query("Alarm question.", review=lambda draft: False)
        verify.assert_not_called()
        self.assertEqual(result["status"], "REVIEW_CANCELLED")
        self.assertNotIn("verification", result)

    def test_approved_draft_retains_review_provenance(self):
        with patch.object(pipeline, "translate_to_logic", return_value=DRAFT):
            result = pipeline.process_query("Fixture question.", review=lambda draft: True)
        self.assertEqual(result["verification"]["status"], "ENTAILED")
        self.assertEqual(result["formula_source"], "llm_reviewed")
        self.assertFalse(result["translation"]["fidelity_verified"])

    def test_provider_failure_to_manual_cli(self):
        inputs = ["Alarm question.", "END", "y", "PL", "A -> L", "L", "END", "A"]
        failure = translator.TranslationRequestError("Fixture provider unavailable.")
        with patch.object(translator, "call_groq", side_effect=failure):
            with patch("builtins.input", side_effect=inputs), redirect_stdout(StringIO()) as output:
                inference.english_problem("AUTO")
        text = output.getvalue()
        self.assertIn("Fixture provider unavailable.", text)
        self.assertIn("manually entered formulas (offline)", text)
        self.assertIn("Status: UNKNOWN", text)
        self.assertIn("A: False", text)
        self.assertIn("L: True", text)

    def test_cli_allows_correction_after_declining_the_draft(self):
        inputs = ["Alarm question.", "END", "n", "y", "", "A -> L", "L", "END", "A"]
        with patch.object(pipeline, "translate_to_logic", return_value=DRAFT):
            with patch("builtins.input", side_effect=inputs), redirect_stdout(StringIO()) as output:
                inference.english_problem("PL")
        text = output.getvalue()
        self.assertIn("L -> A", text)
        self.assertIn("A -> L", text)
        self.assertIn("Status: UNKNOWN", text)
        self.assertNotIn("Status: ENTAILED", text)


if __name__ == "__main__":
    main(verbosity=2)
