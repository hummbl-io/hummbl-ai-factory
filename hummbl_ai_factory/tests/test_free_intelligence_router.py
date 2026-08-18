"""
Tests for free_intelligence_router.py — stdlib-only.

Run: python -m pytest tests/ -v
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from free_intelligence_router import (
    OPERATORS,
    LEXICON,
    VERNACULAR,
    classify_decision,
    generate_audit,
    select_operators,
    validate_receipt,
)


class TestOperatorLibrary(unittest.TestCase):
    def test_all_12_operators_present(self):
        self.assertEqual(len(OPERATORS), 12)

    def test_operator_has_required_fields(self):
        for op_id, op in OPERATORS.items():
            with self.subTest(op=op_id):
                self.assertIn("id", op)
                self.assertIn("canonical_name", op)
                self.assertIn("definition", op)
                self.assertIn("operator_pattern", op)
                self.assertIn("receipt_event", op)
                self.assertIn("evidence_status", op)
                self.assertIn("governance_status", op)

    def test_all_operators_canonical(self):
        for op_id, op in OPERATORS.items():
            with self.subTest(op=op_id):
                self.assertEqual(op["governance_status"], "canonical")


class TestLexicon(unittest.TestCase):
    def test_lexicon_mappings_exist(self):
        self.assertGreater(len(LEXICON), 0)

    def test_lexicon_maps_to_valid_operators(self):
        for phrase, mapping in LEXICON.items():
            for op_id in mapping["operators"]:
                with self.subTest(phrase=phrase, op=op_id):
                    self.assertIn(op_id, OPERATORS)


class TestVernacular(unittest.TestCase):
    def test_vernacular_profiles_exist(self):
        expected = {"founder", "operator", "consumer", "builder", "team"}
        self.assertTrue(expected.issubset(set(VERNACULAR.keys())))

    def test_vernacular_has_inversion_prompt(self):
        for profile in VERNACULAR:
            with self.subTest(profile=profile):
                self.assertIn("inversion", VERNACULAR[profile])


class TestClassifyDecision(unittest.TestCase):
    def test_launch_timing(self):
        dtype, stakes, rev = classify_decision("Should I launch the product?")
        self.assertEqual(dtype, "launch_timing")

    def test_personnel(self):
        dtype, stakes, rev = classify_decision("Should I hire this engineer?")
        self.assertEqual(dtype, "personnel")

    def test_financial(self):
        dtype, stakes, rev = classify_decision("Should I invest $100K?")
        self.assertEqual(dtype, "financial")

    def test_existential_stakes(self):
        dtype, stakes, rev = classify_decision("This is a company survival decision.")
        self.assertEqual(stakes, "existential")

    def test_irreversible(self):
        dtype, stakes, rev = classify_decision("This is permanent and cannot be undone.")
        self.assertEqual(rev, "irreversible")


class TestSelectOperators(unittest.TestCase):
    def test_selects_at_least_one_operator(self):
        ops = select_operators("Should I launch?", "founder", "launch_timing", "medium")
        self.assertGreater(len(ops), 0)

    def test_selects_only_valid_operators(self):
        ops = select_operators("Should I launch?", "founder", "launch_timing", "medium")
        for op in ops:
            self.assertIn(op, OPERATORS)

    def test_no_duplicates(self):
        ops = select_operators("How could this fail?", "founder", "general", "medium")
        self.assertEqual(len(ops), len(set(ops)))

    def test_max_six_operators(self):
        ops = select_operators("What am I missing? How could this fail?", "founder", "general", "high")
        self.assertLessEqual(len(ops), 6)


class TestGenerateAudit(unittest.TestCase):
    def test_generates_receipt(self):
        result = generate_audit("Should I launch?", "founder")
        self.assertIn("receipt", result)
        self.assertIn("audit_markdown", result)
        receipt = result["receipt"]
        self.assertTrue(receipt["receipt_id"].startswith("rr_"))
        self.assertEqual(receipt["event_type"], "reasoning_receipt.created")
        self.assertEqual(receipt["profile"], "founder")

    def test_receipt_has_model_stack(self):
        result = generate_audit("Should I launch?", "founder")
        receipt = result["receipt"]
        self.assertGreater(len(receipt["model_stack"]), 0)

    def test_audit_has_markdown(self):
        result = generate_audit("Should I launch?", "founder")
        self.assertIn("# Reasoning Audit", result["audit_markdown"])

    def test_different_profiles_different_output(self):
        founder = generate_audit("Should I launch?", "founder")
        consumer = generate_audit("Should I launch?", "consumer")
        self.assertEqual(founder["receipt"]["profile"], "founder")
        self.assertEqual(consumer["receipt"]["profile"], "consumer")


class TestValidateReceipt(unittest.TestCase):
    def test_valid_receipt_passes(self):
        result = generate_audit("Test", "general")
        validation = validate_receipt(result["receipt"])
        self.assertTrue(validation["valid"])
        self.assertEqual(validation["errors"], [])

    def test_missing_field_fails(self):
        receipt = generate_audit("Test", "general")["receipt"]
        del receipt["confidence"]
        validation = validate_receipt(receipt)
        self.assertFalse(validation["valid"])
        self.assertIn("Missing required key: confidence", validation["errors"])

    def test_bad_stakes_fails(self):
        receipt = generate_audit("Test", "general")["receipt"]
        receipt["stakes"] = "invalid"
        validation = validate_receipt(receipt)
        self.assertFalse(validation["valid"])
        self.assertTrue(any("stakes" in e for e in validation["errors"]))


if __name__ == "__main__":
    unittest.main()
