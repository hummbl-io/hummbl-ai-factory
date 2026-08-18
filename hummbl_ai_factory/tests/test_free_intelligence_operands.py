"""
Tests for Free Intelligence operand layer — stdlib-only.

Run: python -m pytest tests/ -v
"""

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from free_intelligence_router import (
    OPERAND_PATTERNS,
    OPERAND_OPERATOR_MATRIX,
    OPERAND_PROMPTS,
    OPERAND_REGISTRY,
    OPERATORS,
    classify_decision,
    detect_operand,
    generate_audit,
    select_operators_by_operand,
)


class TestOperandPatterns(unittest.TestCase):
    def test_all_operands_have_keywords_and_phrases(self):
        for operand_type, patterns in OPERAND_PATTERNS.items():
            with self.subTest(operand=operand_type):
                self.assertIn("keywords", patterns)
                self.assertIn("phrases", patterns)
                self.assertGreater(len(patterns["keywords"]), 0)
                self.assertGreater(len(patterns["phrases"]), 0)

    def test_all_detectable_operands_have_registry_metadata(self):
        required_fields = {
            "id",
            "name",
            "parent_operand",
            "description",
            "user_prompt",
            "receipt_type",
        }
        for operand_type in list(OPERAND_PATTERNS) + ["general"]:
            with self.subTest(operand=operand_type):
                self.assertIn(operand_type, OPERAND_REGISTRY)
                metadata = OPERAND_REGISTRY[operand_type]
                self.assertTrue(required_fields.issubset(metadata))
                for field in required_fields:
                    self.assertGreater(len(metadata[field]), 0)
                self.assertEqual(metadata["id"], f"operand.{operand_type}")

    def test_v0_2_operands_have_distinct_receipt_types(self):
        receipt_types = [
            OPERAND_REGISTRY[operand]["receipt_type"]
            for operand in TestOperandOperatorMatrix.V0_2_OPERANDS
        ]
        self.assertEqual(len(receipt_types), len(set(receipt_types)))


class TestOperandOperatorMatrix(unittest.TestCase):
    V0_1_OPERANDS = [
        "decision", "claim", "strategy", "product_idea", "feature",
        "icp", "offer", "pricing_model", "experiment", "hire",
        "workflow", "agent_plan"
    ]
    V0_2_OPERANDS = [
        "roadmap_item", "customer_feedback", "memo", "meeting_agenda",
        "resource_allocation", "fundraising_narrative", "partnership",
        "policy", "system_prompt", "tool_call_plan", "permission_request",
        "receipt", "doctrine"
    ]

    def test_all_operands_map_to_valid_operators(self):
        for operand_type, ops in OPERAND_OPERATOR_MATRIX.items():
            operator_ids = list(ops.keys()) if isinstance(ops, dict) else list(ops)
            for op_id in operator_ids:
                with self.subTest(operand=operand_type, operator=op_id):
                    self.assertIn(op_id, OPERATORS)

    def test_all_v0_1_and_v0_2_operands_in_matrix(self):
        for op in self.V0_1_OPERANDS + self.V0_2_OPERANDS:
            with self.subTest(operand=op):
                self.assertIn(op, OPERAND_OPERATOR_MATRIX)

    def test_all_operands_have_weights_or_list_entries(self):
        for operand_type, ops in OPERAND_OPERATOR_MATRIX.items():
            with self.subTest(operand=operand_type):
                self.assertTrue(isinstance(ops, dict) or isinstance(ops, (list, tuple, set)))


class TestOperandPrompts(unittest.TestCase):
    V0_1_OPERANDS = TestOperandOperatorMatrix.V0_1_OPERANDS
    V0_2_OPERANDS = TestOperandOperatorMatrix.V0_2_OPERANDS

    def test_all_profiles_have_prompts(self):
        expected_profiles = {"founder", "operator", "builder", "team", "consumer"}
        self.assertTrue(expected_profiles.issubset(set(OPERAND_PROMPTS.keys())))

    def test_all_v0_1_and_v0_2_operands_have_prompts(self):
        for profile, prompts in OPERAND_PROMPTS.items():
            for op in self.V0_1_OPERANDS + self.V0_2_OPERANDS:
                with self.subTest(profile=profile, operand=op):
                    self.assertIn(op, prompts)
                    self.assertGreater(len(prompts[op]), 0)


class TestDetectOperand(unittest.TestCase):
    def test_detects_decision(self):
        result = detect_operand("Should I launch this product now?")
        self.assertEqual(result["operand_type"], "decision")
        self.assertGreater(result["confidence"], 0)

    def test_detects_claim(self):
        result = detect_operand("I believe this market is worth $1B")
        self.assertEqual(result["operand_type"], "claim")
        self.assertGreater(result["confidence"], 0)

    def test_detects_strategy(self):
        result = detect_operand("Our strategy is to focus on enterprise first")
        self.assertEqual(result["operand_type"], "strategy")
        self.assertGreater(result["confidence"], 0)

    def test_detects_product_idea(self):
        result = detect_operand("The product idea is a reasoning audit tool")
        self.assertEqual(result["operand_type"], "product_idea")
        self.assertGreater(result["confidence"], 0)

    def test_detects_feature(self):
        result = detect_operand("We are considering building a new feature")
        self.assertEqual(result["operand_type"], "feature")
        self.assertGreater(result["confidence"], 0)

    def test_detects_icp(self):
        result = detect_operand("Our ideal customer is a founder-led AI startup")
        self.assertEqual(result["operand_type"], "icp")
        self.assertGreater(result["confidence"], 0)

    def test_detects_offer(self):
        result = detect_operand("The offer is $99/month for unlimited audits")
        self.assertEqual(result["operand_type"], "offer")
        self.assertGreater(result["confidence"], 0)

    def test_detects_pricing_model(self):
        result = detect_operand("We plan to charge $49/month")
        self.assertEqual(result["operand_type"], "pricing_model")
        self.assertGreater(result["confidence"], 0)

    def test_detects_experiment(self):
        result = detect_operand("We want to test whether users will export receipts")
        self.assertEqual(result["operand_type"], "experiment")
        self.assertGreater(result["confidence"], 0)

    def test_detects_hire(self):
        result = detect_operand("We are considering hiring a senior engineer")
        self.assertEqual(result["operand_type"], "hire")
        self.assertGreater(result["confidence"], 0)

    def test_detects_workflow(self):
        result = detect_operand("The workflow is broken and needs fixing")
        self.assertEqual(result["operand_type"], "workflow")
        self.assertGreater(result["confidence"], 0)

    def test_detects_agent_plan(self):
        result = detect_operand("The agent is about to update production")
        self.assertEqual(result["operand_type"], "agent_plan")
        self.assertGreater(result["confidence"], 0)

    def test_detects_roadmap_item(self):
        result = detect_operand("We are prioritizing which roadmap item to ship next")
        self.assertEqual(result["operand_type"], "roadmap_item")
        self.assertGreater(result["confidence"], 0)

    def test_detects_customer_feedback(self):
        result = detect_operand("Three pilot users said the receipt export is the most valuable part")
        self.assertEqual(result["operand_type"], "customer_feedback")
        self.assertGreater(result["confidence"], 0)

    def test_detects_memo(self):
        result = detect_operand("The memo says we should defer the launch by one week")
        self.assertEqual(result["operand_type"], "memo")
        self.assertGreater(result["confidence"], 0)

    def test_detects_meeting_agenda(self):
        result = detect_operand("The meeting agenda for tomorrow is a decision meeting")
        self.assertEqual(result["operand_type"], "meeting_agenda")
        self.assertGreater(result["confidence"], 0)

    def test_detects_resource_allocation(self):
        result = detect_operand("We need to allocate budget and attention to retention work")
        self.assertEqual(result["operand_type"], "resource_allocation")
        self.assertGreater(result["confidence"], 0)

    def test_detects_fundraising_narrative(self):
        result = detect_operand("Our fundraising narrative is improving every pitch update")
        self.assertEqual(result["operand_type"], "fundraising_narrative")
        self.assertGreater(result["confidence"], 0)

    def test_detects_partnership(self):
        result = detect_operand("We are considering a strategic partnership with a channel partner")
        self.assertEqual(result["operand_type"], "partnership")
        self.assertGreater(result["confidence"], 0)

    def test_detects_policy(self):
        result = detect_operand("The policy is we should avoid irreversible actions without testing")
        self.assertEqual(result["operand_type"], "policy")
        self.assertGreater(result["confidence"], 0)

    def test_detects_system_prompt(self):
        result = detect_operand("The system prompt says the agent should ask before edits")
        self.assertEqual(result["operand_type"], "system_prompt")
        self.assertGreater(result["confidence"], 0)

    def test_detects_tool_call_plan(self):
        result = detect_operand("The tool call plan is to commit, send a bus message, then post to slack")
        self.assertEqual(result["operand_type"], "tool_call_plan")
        self.assertGreater(result["confidence"], 0)

    def test_detects_permission_request(self):
        result = detect_operand("The agent is requesting permission to modify production code")
        self.assertEqual(result["operand_type"], "permission_request")
        self.assertGreater(result["confidence"], 0)

    def test_detects_receipt(self):
        result = detect_operand("Review this prior receipt against new evidence")
        self.assertEqual(result["operand_type"], "receipt")
        self.assertGreater(result["confidence"], 0)

    def test_detects_doctrine(self):
        result = detect_operand("Our doctrine is no shipping without evidence")
        self.assertEqual(result["operand_type"], "doctrine")
        self.assertGreater(result["confidence"], 0)

    def test_fallback_general(self):
        result = detect_operand("Hello world this is random text")
        self.assertEqual(result["operand_type"], "general")
        self.assertEqual(result["confidence"], 0.0)

    def test_modal_keywords_do_not_match_inside_larger_words(self):
        maybe = detect_operand("Maybe we should launch next week.")
        mustache = detect_operand("A mustache is not a governance instruction.")

        self.assertEqual(maybe["operand_type"], "general")
        self.assertNotIn("may", maybe["matched_keywords"])
        self.assertNotIn("must", mustache["matched_keywords"])


class TestSelectOperatorsByOperand(unittest.TestCase):
    def test_selects_relevant_operators(self):
        ops = select_operators_by_operand("decision", "founder", "Should I launch?", "high")
        self.assertGreater(len(ops), 0)
        self.assertIn("base120.inversion", ops)

    def test_selects_claim_operators(self):
        ops = select_operators_by_operand("claim", "founder", "I believe...", "medium")
        self.assertIn("base120.first_principles", ops)

    def test_selects_agent_plan_operators(self):
        ops = select_operators_by_operand("agent_plan", "builder", "Agent will update prod", "high")
        self.assertIn("base120.premortem", ops)

    def test_max_six_operators(self):
        ops = select_operators_by_operand("strategy", "founder", "Our strategy is...", "high")
        self.assertLessEqual(len(ops), 6)

    def test_no_duplicates(self):
        ops = select_operators_by_operand("decision", "founder", "Should I decide?", "high")
        self.assertEqual(len(ops), len(set(ops)))

    def test_weighted_scoring_prefers_weighted_best_operator(self):
        ops = select_operators_by_operand("decision", "founder", "Should I launch now?", "high")
        self.assertEqual(ops[0], "base120.inversion")

    def test_profile_boosts_adjust_ranking(self):
        builder_ops = select_operators_by_operand("decision", "builder", "Should I launch now?", "high")
        self.assertIn("base120.premortem", builder_ops)

    def test_stakes_boosts_adjust_ranking(self):
        irreversible_ops = select_operators_by_operand(
            "tool_call_plan",
            "founder",
            "The action cannot be undone and is irreversible",
            "irreversible",
        )
        self.assertIn("base120.optionality", irreversible_ops)

    def test_high_stakes_boost_adds_premortem_without_dominating_matrix(self):
        builder_ops = select_operators_by_operand("decision", "builder", "Should I launch now?", "high")
        self.assertIn("base120.premortem", builder_ops)
        self.assertEqual(builder_ops[0], "base120.inversion")


class TestGenerateAuditWithOperand(unittest.TestCase):
    def test_includes_operand_in_receipt(self):
        result = generate_audit("Should I launch?", "founder")
        receipt = result["receipt"]
        self.assertIn("operand", receipt)
        self.assertIn("operand_type", receipt["operand"])
        self.assertIn("operand_confidence", receipt["operand"])

    def test_operand_override(self):
        result = generate_audit("Should I launch?", "founder", operand_type="claim")
        receipt = result["receipt"]
        self.assertEqual(receipt["operand"]["operand_type"], "claim")
        self.assertEqual(receipt["operand"]["operand_confidence"], 1.0)

    def test_detected_operand_in_audit_markdown(self):
        result = generate_audit("Should I launch?", "founder")
        self.assertIn("Detected Operand", result["audit_markdown"])

    def test_returns_operand_metadata(self):
        result = generate_audit("Should I launch?", "founder")
        self.assertIn("operand", result)
        self.assertEqual(result["operand"]["operand_type"], "decision")

    def test_receipt_includes_registry_metadata(self):
        result = generate_audit(
            "The system prompt tells the agent to run tests before edits.",
            "builder",
        )
        receipt = result["receipt"]
        operand = receipt["operand"]
        self.assertEqual(receipt["receipt_type"], "system_prompt_audit_receipt")
        self.assertEqual(operand["id"], "operand.system_prompt")
        self.assertEqual(operand["parent_operand"], "policy")
        self.assertEqual(operand["receipt_type"], "system_prompt_audit_receipt")
        self.assertIn("description", operand)


class TestBoundaryRegression(unittest.TestCase):
    def test_companywide_does_not_trigger_company_existential_stakes(self):
        _decision_type, stakes, _reversibility = classify_decision(
            "This companywide memo is routine."
        )
        self.assertEqual(stakes, "low")

    def test_accompany_does_not_trigger_company_existential_stakes(self):
        _decision_type, stakes, _reversibility = classify_decision(
            "Accompany the launch notes with a receipt."
        )
        self.assertEqual(stakes, "low")

    def test_indie_does_not_trigger_die_existential_stakes(self):
        _decision_type, stakes, _reversibility = classify_decision(
            "Indie founders need a simple receipt export."
        )
        self.assertEqual(stakes, "low")

    def test_partnership_does_not_trigger_ship_launch_timing(self):
        decision_type, _stakes, _reversibility = classify_decision(
            "This is a partnership memo about a channel partner."
        )
        self.assertEqual(decision_type, "general")


class TestGoldenFixtures(unittest.TestCase):
    def setUp(self):
        fixture_path = os.path.join(os.path.dirname(__file__), "fixtures", "free_intelligence_fixtures.json")
        with open(fixture_path, "r", encoding="utf-8") as f:
            self.fixtures = json.load(f)["fixtures"]

    def test_all_fixtures_pass_operand_detection(self):
        for fixture in self.fixtures:
            with self.subTest(fixture=fixture["id"]):
                result = detect_operand(fixture["input"])
                self.assertEqual(
                    result["operand_type"],
                    fixture["expected_operand"],
                    f"Expected {fixture['expected_operand']} but got {result['operand_type']} for: {fixture['input'][:50]}"
                )

    def test_all_fixtures_generate_valid_receipts(self):
        for fixture in self.fixtures:
            with self.subTest(fixture=fixture["id"]):
                result = generate_audit(fixture["input"], fixture["profile"])
                receipt = result["receipt"]
                self.assertTrue(receipt["receipt_id"].startswith("rr_"))
                self.assertEqual(receipt["event_type"], "reasoning_receipt.created")
                self.assertEqual(receipt["profile"], fixture["profile"])
                self.assertIn("operand", receipt)
                self.assertGreater(len(receipt["model_stack"]), 0)

    def test_fixtures_match_expected_operators(self):
        for fixture in self.fixtures:
            with self.subTest(fixture=fixture["id"]):
                result = generate_audit(fixture["input"], fixture["profile"])
                selected = set(result["receipt"]["model_stack"])
                expected_ops = set(fixture.get("expected_operators", []))
                self.assertTrue(
                    expected_ops.issubset(selected),
                    f"Missing expected operators for {fixture['id']}: {expected_ops - selected}"
                )


if __name__ == "__main__":
    unittest.main()
