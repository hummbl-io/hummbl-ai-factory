"""
free_intelligence_router.py — Free Intelligence Reasoning Audit Engine v0.1

Canonical implementation of the Free Intelligence MVP per
FREE_INTELLIGENCE_IP_PRODUCT_SPEC_v0_2.md.

Takes a decision/claim/idea + profile, returns:
  - decision classification
  - stakes and reversibility
  - recommended mental model stack
  - strongest case / invalidation pass
  - missing evidence / risks
  - next action / confidence boundary
  - structured reasoning receipt (validates against reasoning_receipt_schema_v0_1.json)

Usage:
  python free_intelligence_router.py audit --input "Should I launch now?" --profile founder
  python free_intelligence_router.py operator --id base120.inversion
  python free_intelligence_router.py validate --receipt receipt.json

All stdlib-only. No external dependencies.
"""

import argparse
import hashlib
import json
import os
import random
import re
import sys
import time
from pathlib import Path


# =============================================================================
# CANONICAL OPERATOR LIBRARY — 12 starter operators
# =============================================================================

OPERATORS = {
    "base120.first_principles": {
        "id": "base120.first_principles",
        "canonical_name": "First Principles",
        "aliases": ["decomposition", "fundamental analysis", "root cause"],
        "item_type": "mental_model",
        "formal_rule_type": "canon",
        "definition": "Break a problem down to its fundamental truths and rebuild from there.",
        "operator_pattern": {
            "input": "complex problem, existing assumptions, inherited reasoning",
            "operation": "strip away analogy and inherited assumptions; identify irreducible truths; rebuild reasoning from fundamentals",
            "output": "fundamental truths, rebuilt reasoning, eliminated assumptions",
            "failure_check": "Did the output identify at least one inherited assumption that was challenged?"
        },
        "compatible_profiles": ["founder", "operator", "agent", "team", "consumer"],
        "receipt_event": "operator_applied.first_principles",
        "evidence_status": "supported",
        "governance_status": "canonical",
    },
    "base120.inversion": {
        "id": "base120.inversion",
        "canonical_name": "Inversion",
        "aliases": ["failure mode thinking", "reverse thinking", "avoidance strategy"],
        "item_type": "mental_model",
        "formal_rule_type": "canon",
        "definition": "Analyze a desired outcome by reversing it into failure conditions and prevention strategies.",
        "operator_pattern": {
            "input": "goal, plan, desired outcome, risk surface",
            "operation": "reverse desired state into failure modes and blockers",
            "output": "avoid-list, failure modes, prevention protocol",
            "failure_check": "Did the output identify concrete failure mechanisms rather than generic fears?"
        },
        "compatible_profiles": ["founder", "operator", "agent", "team", "consumer"],
        "receipt_event": "operator_applied.inversion",
        "evidence_status": "supported",
        "governance_status": "canonical",
    },
    "base120.second_order_thinking": {
        "id": "base120.second_order_thinking",
        "canonical_name": "Second-Order Thinking",
        "aliases": ["consequences", "ripple effects", "downstream analysis"],
        "item_type": "mental_model",
        "formal_rule_type": "canon",
        "definition": "Evaluate the consequences of consequences, not just immediate outcomes.",
        "operator_pattern": {
            "input": "proposed action, immediate expected outcome, time horizon",
            "operation": "trace effects one and two steps beyond immediate outcome",
            "output": "second-order effects, third-order hints, temporal risk map",
            "failure_check": "Did the output identify at least one non-obvious downstream effect?"
        },
        "compatible_profiles": ["founder", "operator", "agent", "team", "consumer"],
        "receipt_event": "operator_applied.second_order_thinking",
        "evidence_status": "supported",
        "governance_status": "canonical",
    },
    "base120.opportunity_cost": {
        "id": "base120.opportunity_cost",
        "canonical_name": "Opportunity Cost",
        "aliases": ["trade-off analysis", "next-best alternative", "sacrifice evaluation"],
        "item_type": "mental_model",
        "formal_rule_type": "canon",
        "definition": "Evaluate what you give up by choosing one path over alternatives.",
        "operator_pattern": {
            "input": "chosen path, available alternatives, resource constraints",
            "operation": "enumerate alternatives; quantify what each gives up; compare against chosen path",
            "output": "opportunity cost list, alternative valuation, regret surface",
            "failure_check": "Did the output identify at least one meaningful alternative that was foregone?"
        },
        "compatible_profiles": ["founder", "operator", "agent", "team", "consumer"],
        "receipt_event": "operator_applied.opportunity_cost",
        "evidence_status": "supported",
        "governance_status": "canonical",
    },
    "base120.pareto": {
        "id": "base120.pareto",
        "canonical_name": "Pareto Principle",
        "aliases": ["80/20 rule", "vital few", "concentration of effects"],
        "item_type": "mental_model",
        "formal_rule_type": "canon",
        "definition": "Identify the minority of inputs that produce the majority of outcomes.",
        "operator_pattern": {
            "input": "effort distribution, outcome distribution, activity list",
            "operation": "rank inputs by output contribution; identify top 20% producing 80%",
            "output": "vital few list, trivial many list, leverage points",
            "failure_check": "Did the output identify specific high-leverage actions, not just the general principle?"
        },
        "compatible_profiles": ["founder", "operator", "agent", "team", "consumer"],
        "receipt_event": "operator_applied.pareto",
        "evidence_status": "supported",
        "governance_status": "canonical",
    },
    "base120.base_rates": {
        "id": "base120.base_rates",
        "canonical_name": "Base Rates",
        "aliases": ["statistical base rate", "prior probability", "reference class"],
        "item_type": "mental_model",
        "formal_rule_type": "canon",
        "definition": "Start with the general statistical probability before adjusting for specific circumstances.",
        "operator_pattern": {
            "input": "specific case, reference class, available statistics",
            "operation": "identify reference class; find base rate; adjust for specific evidence",
            "output": "base rate estimate, adjustment factors, adjusted probability",
            "failure_check": "Did the output start with a reference class base rate before adjusting?"
        },
        "compatible_profiles": ["founder", "operator", "agent", "team", "consumer"],
        "receipt_event": "operator_applied.base_rates",
        "evidence_status": "supported",
        "governance_status": "canonical",
    },
    "base120.systems_thinking": {
        "id": "base120.systems_thinking",
        "canonical_name": "Systems Thinking",
        "aliases": ["feedback loops", "holistic analysis", "interconnection mapping"],
        "item_type": "mental_model",
        "formal_rule_type": "canon",
        "definition": "Analyze how parts of a system interact, including feedback loops and emergent behavior.",
        "operator_pattern": {
            "input": "system components, relationships, boundaries",
            "operation": "map components; identify feedback loops; trace emergent behavior",
            "output": "system map, feedback loops, leverage points, emergent risks",
            "failure_check": "Did the output identify at least one feedback loop or emergent property?"
        },
        "compatible_profiles": ["founder", "operator", "agent", "team", "consumer"],
        "receipt_event": "operator_applied.systems_thinking",
        "evidence_status": "supported",
        "governance_status": "canonical",
    },
    "base120.premortem": {
        "id": "base120.premortem",
        "canonical_name": "Pre-Mortem",
        "aliases": ["prospective hindsight", "assume failure", "failure simulation"],
        "item_type": "mental_model",
        "formal_rule_type": "canon",
        "definition": "Assume a project or decision has already failed, then work backward to identify why.",
        "operator_pattern": {
            "input": "proposed project/decision, success criteria, timeline",
            "operation": "assume failure has occurred; generate plausible failure narratives; identify prevention actions",
            "output": "failure narratives, root causes, prevention protocol, early warning signals",
            "failure_check": "Did the output generate at least one specific, plausible failure narrative?"
        },
        "compatible_profiles": ["founder", "operator", "agent", "team", "consumer"],
        "receipt_event": "operator_applied.premortem",
        "evidence_status": "supported",
        "governance_status": "canonical",
    },
    "base120.regret_minimization": {
        "id": "base120.regret_minimization",
        "canonical_name": "Regret Minimization",
        "aliases": ["Jeff Bezos framework", "future self", "minimize regret"],
        "item_type": "mental_model",
        "formal_rule_type": "canon",
        "definition": "Project yourself into the future and choose the path that minimizes long-term regret.",
        "operator_pattern": {
            "input": "decision options, time horizon (typically 10+ years), values",
            "operation": "project to future self; evaluate regret of each path; choose minimizing path",
            "output": "regret assessment per path, recommended path, future self narrative",
            "failure_check": "Did the output project at least 5 years into the future?"
        },
        "compatible_profiles": ["founder", "operator", "team", "consumer"],
        "receipt_event": "operator_applied.regret_minimization",
        "evidence_status": "supported",
        "governance_status": "canonical",
    },
    "base120.expected_value": {
        "id": "base120.expected_value",
        "canonical_name": "Expected Value",
        "aliases": ["EV calculation", "probability-weighted outcome", "decision under uncertainty"],
        "item_type": "mental_model",
        "formal_rule_type": "canon",
        "definition": "Calculate the probability-weighted average of all possible outcomes.",
        "operator_pattern": {
            "input": "possible outcomes, probabilities, payoffs/costs",
            "operation": "enumerate outcomes; assign probabilities; calculate EV for each; compare",
            "output": "EV per option, risk-adjusted ranking, decision recommendation",
            "failure_check": "Did the output include explicit probability estimates?"
        },
        "compatible_profiles": ["founder", "operator", "agent", "team", "consumer"],
        "receipt_event": "operator_applied.expected_value",
        "evidence_status": "supported",
        "governance_status": "canonical",
    },
    "base120.optionality": {
        "id": "base120.optionality",
        "canonical_name": "Optionality",
        "aliases": ["preserving options", "asymmetric upside", "flexibility premium"],
        "item_type": "mental_model",
        "formal_rule_type": "canon",
        "definition": "Prefer decisions that preserve future flexibility and asymmetric upside.",
        "operator_pattern": {
            "input": "decision options, irreversibility assessment, future uncertainty",
            "operation": "assess reversibility of each option; identify option-preserving paths; evaluate asymmetric payoffs",
            "output": "optionality ranking, irreversibility map, flexibility recommendations",
            "failure_check": "Did the output identify which options are reversible vs irreversible?"
        },
        "compatible_profiles": ["founder", "operator", "agent", "team", "consumer"],
        "receipt_event": "operator_applied.optionality",
        "evidence_status": "supported",
        "governance_status": "canonical",
    },
    "base120.stakeholder_mapping": {
        "id": "base120.stakeholder_mapping",
        "canonical_name": "Stakeholder Mapping",
        "aliases": ["interest mapping", "power grid", "influence analysis"],
        "item_type": "mental_model",
        "formal_rule_type": "canon",
        "definition": "Identify who is affected by a decision, their interests, and their influence.",
        "operator_pattern": {
            "input": "decision scope, known parties, power dynamics",
            "operation": "enumerate stakeholders; map interests; assess influence; identify alignment/conflict",
            "output": "stakeholder map, interest grid, influence ranking, conflict warnings",
            "failure_check": "Did the output identify at least one stakeholder whose interests conflict with the decision?"
        },
        "compatible_profiles": ["founder", "operator", "agent", "team", "consumer"],
        "receipt_event": "operator_applied.stakeholder_mapping",
        "evidence_status": "supported",
        "governance_status": "canonical",
    },
}


# =============================================================================
# LEXICON — Maps human phrases to canonical operators
# =============================================================================

LEXICON = {
    "what am i missing": {
        "canonical_intent": "blind_spot_scan",
        "operators": ["base120.inversion", "base120.second_order_thinking", "base120.stakeholder_mapping"],
    },
    "how could this fail": {
        "canonical_intent": "failure_analysis",
        "operators": ["base120.inversion", "base120.premortem", "base120.systems_thinking"],
    },
    "what happens next": {
        "canonical_intent": "consequence_prediction",
        "operators": ["base120.second_order_thinking", "base120.systems_thinking"],
    },
    "what is the real bottleneck": {
        "canonical_intent": "constraint_identification",
        "operators": ["base120.pareto", "base120.first_principles", "base120.systems_thinking"],
    },
    "is this actually true": {
        "canonical_intent": "claim_validation",
        "operators": ["base120.first_principles", "base120.base_rates"],
    },
    "what should i do": {
        "canonical_intent": "decision_support",
        "operators": ["base120.expected_value", "base120.opportunity_cost", "base120.regret_minimization"],
    },
    "what am i saying no to": {
        "canonical_intent": "trade_off_analysis",
        "operators": ["base120.opportunity_cost", "base120.optionality"],
    },
    "where is the loop": {
        "canonical_intent": "system_analysis",
        "operators": ["base120.systems_thinking", "base120.second_order_thinking"],
    },
    "assume this failed": {
        "canonical_intent": "failure_simulation",
        "operators": ["base120.premortem", "base120.inversion"],
    },
}


# =============================================================================
# PROFILE-SPECIFIC VERNACULAR
# =============================================================================

VERNACULAR = {
    "founder": {
        "inversion": "What kills this?",
        "opportunity_cost": "What am I saying no to?",
        "systems_thinking": "Where is the loop?",
        "premortem": "Assume this failed. Why?",
        "regret_minimization": "What will I regret in 10 years?",
        "optionality": "Can I reverse this if I'm wrong?",
    },
    "operator": {
        "inversion": "What are the failure modes?",
        "opportunity_cost": "What is the next-best alternative?",
        "systems_thinking": "What are the feedback loops?",
        "premortem": "Six months from now, why did this fail?",
        "regret_minimization": "What decision preserves optionality?",
        "optionality": "Which path preserves the most flexibility?",
    },
    "consumer": {
        "inversion": "What should I avoid?",
        "opportunity_cost": "What do I give up?",
        "systems_thinking": "How do the parts affect each other?",
        "premortem": "Imagine it went wrong. What happened?",
        "regret_minimization": "What would future me want?",
        "optionality": "Can I change my mind later?",
    },
    "builder": {
        "inversion": "What breaks first under load?",
        "opportunity_cost": "What feature am I not building?",
        "systems_thinking": "What are the integration points?",
        "premortem": "Post-mortem says the root cause was...",
        "regret_minimization": "What tech debt will I regret?",
        "optionality": "Can I swap this component later?",
    },
    "team": {
        "inversion": "What failure modes must we prevent?",
        "opportunity_cost": "What project are we deprioritizing?",
        "systems_thinking": "How does this affect other teams?",
        "premortem": "Retrospective says we should have...",
        "regret_minimization": "What will the team wish we did differently?",
        "optionality": "Can we pilot before committing?",
    },
}


# =============================================================================
# OPERAND DETECTOR — Maps natural language to canonical operand types
# =============================================================================

def _contains_marker(text_lower, marker):
    """Match natural-language markers without firing inside larger words."""
    marker_lower = marker.lower()
    if not marker_lower:
        return False
    if marker_lower[0].isalnum() and marker_lower[-1].isalnum():
        return re.search(rf"(?<!\w){re.escape(marker_lower)}(?!\w)", text_lower) is not None
    return marker_lower in text_lower


def _contains_any_marker(text_lower, markers):
    return any(_contains_marker(text_lower, marker) for marker in markers)


OPERAND_PATTERNS = {
    "decision": {
        "keywords": ["should i", "should we", "decide", "deciding", "choose", "pick", "go with", "opt for", "select"],
        "phrases": ["should i", "should we", "need to decide", "trying to decide", "deciding between", "which should"],
    },
    "claim": {
        "keywords": ["believe", "claim", "assert", "think that", "is true", "is false", "actually", "really"],
        "phrases": ["i believe", "i think", "the claim is", "it is true that", "it is false that", "actually"],
    },
    "strategy": {
        "keywords": ["strategy", "strategic", "plan", "approach", "theory of", "how to win", "positioning"],
        "phrases": ["our strategy", "strategic plan", "theory of", "how we win", "positioning"],
    },
    "product_idea": {
        "keywords": ["product idea", "product concept", "new product", "build a", "create a product", "product proposal"],
        "phrases": ["product idea", "product concept", "build a product", "new product idea"],
    },
    "feature": {
        "keywords": ["feature", "build", "implement", "add", "functionality", "capability"],
        "phrases": ["build a feature", "implement", "add a feature", "new feature", "functionality"],
    },
    "icp": {
        "keywords": ["ideal customer", "icp", "target customer", "customer profile", "who is our customer", "who buys"],
        "phrases": ["ideal customer", "target customer", "customer profile", "who is our customer"],
    },
    "offer": {
        "keywords": ["offer", "proposal", "package", "deal", "proposal to", "value proposition"],
        "phrases": ["the offer", "our offer", "value proposition", "proposal"],
    },
    "pricing_model": {
        "keywords": ["price", "pricing", "charge", "cost", "subscription", "fee", "monetize", "revenue model", "$", "/month", "/year"],
        "phrases": ["pricing model", "how much to charge", "subscription", "monetize", "plan to charge", "charge $"],
    },
    "experiment": {
        "keywords": ["experiment", "test", "pilot", "trial", "a/b test", "validate", "measure"],
        "phrases": ["experiment", "a/b test", "validate", "test whether"],
    },
    "hire": {
        "keywords": ["hire", "hiring", "candidate", "interview", "role", "position", "new team member", "recruit"],
        "phrases": ["hire", "hiring", "candidate", "interview", "new role"],
    },
    "workflow": {
        "keywords": ["workflow", "process", "procedure", "routine", "repeated", "steps", "pipeline"],
        "phrases": ["workflow", "process", "procedure", "steps", "pipeline"],
    },
    "agent_plan": {
        "keywords": ["ai agent", "autonomous", "bot", "execute", "run the agent", "agent plan"],
        "phrases": ["agent is about to", "agent will", "agent execution plan", "agent action plan", "agent plan", "autonomous action", "ai agent"],
    },
    "roadmap_item": {
        "keywords": ["roadmap", "prioritize", "prioritizing", "prioritization", "backlog", "sprint", "ship", "deprioritize", "icebox", "milestone"],
        "phrases": ["roadmap item", "should we prioritize", "should we ship", "deciding whether to prioritize", "backlog item", "product roadmap", "deprioritize this", "remove from roadmap"],
    },
    "customer_feedback": {
        "keywords": ["customer", "interview", "support", "support ticket", "feature request", "churn", "signal", "quote"],
        "phrases": ["customer said", "user said", "support ticket", "feature request", "customer feedback", "users said", "pilot users said"],
    },
    "memo": {
        "keywords": ["memo", "proposal", "brief", "document", "writeup", "strategy memo", "case note", "paper"],
        "phrases": ["memo", "decision memo", "strategy memo", "proposal says", "review this memo", "writeup"],
    },
    "meeting_agenda": {
        "keywords": ["meeting", "agenda", "standup", "sync", "retro", "all-hands", "board"],
        "phrases": ["meeting agenda", "team sync", "weekly review", "board meeting", "decision meeting", "standup agenda"],
    },
    "resource_allocation": {
        "keywords": ["budget", "headcount", "time", "capacity", "resources", "allocate", "compute", "allocation"],
        "phrases": ["allocate resources", "where should we spend", "where should we allocate", "budget decision", "how much budget", "resource allocation"],
    },
    "fundraising_narrative": {
        "keywords": ["fundraising", "raise", "investor", "pitch", "deck", "round", "seed", "series"],
        "phrases": ["fundraising narrative", "investor pitch", "pitch deck", "raising a round", "investor update"],
    },
    "partnership": {
        "keywords": ["partnership", "partner", "integration", "channel", "reseller", "alliance", "strategic partner"],
        "phrases": ["partner with", "strategic partnership", "channel partner", "integration partner", "partnership deal"],
    },
    "policy": {
        "keywords": ["policy", "rule", "allowed", "prohibited", "must", "may", "cannot", "forbidden", "governance"],
        "phrases": ["the policy is", "agents may", "agents must not", "allowed to", "not allowed to", "must not"],
    },
    "system_prompt": {
        "keywords": ["system prompt", "agent instructions", "instructions", "developer prompt", "guardrails", "tool use", "prompt"],
        "phrases": ["system prompt", "agent instructions", "prompt says", "developer prompt", "the agent should"],
    },
    "tool_call_plan": {
        "keywords": ["tool", "api", "call", "tool call", "api call"],
        "phrases": ["the tool call plan is", "tool call", "api call", "agent will call", "agent is about to deploy", "about to call"],
    },
    "permission_request": {
        "keywords": ["permission", "approve", "authorize", "confirm", "allow", "approval", "requesting permission", "needs approval"],
        "phrases": ["requesting permission", "needs approval", "should i approve", "authorize this action", "human approval", "approve this"],
    },
    "receipt": {
        "keywords": ["receipt", "audit", "log", "record", "decision log", "postmortem", "reasoning receipt", "prior decision"],
        "phrases": ["review this prior", "review this receipt", "old decision", "was this reasoning sound", "what changed since", "postmortem review"],
    },
    "doctrine": {
        "keywords": ["doctrine", "principles", "values", "operating system", "constitution", "non-negotiables", "interpretation"],
        "phrases": ["our doctrine is", "my principles are", "operating doctrine", "non-negotiables", "team principles"],
    },
}

OPERAND_REGISTRY = {
    "decision": {
        "id": "operand.decision",
        "name": "Decision",
        "parent_operand": "work_object",
        "description": "A choice between paths, options, commitments, or actions.",
        "user_prompt": "I need to decide whether to...",
        "receipt_type": "decision_reasoning_receipt",
    },
    "claim": {
        "id": "operand.claim",
        "name": "Claim",
        "parent_operand": "work_object",
        "description": "A truth-bearing assertion that needs evidence, disproof, or qualification.",
        "user_prompt": "I believe that...",
        "receipt_type": "claim_audit_receipt",
    },
    "strategy": {
        "id": "operand.strategy",
        "name": "Strategy",
        "parent_operand": "work_object",
        "description": "A plan or theory for winning, sequencing, positioning, or allocating effort.",
        "user_prompt": "Our strategy is...",
        "receipt_type": "strategy_audit_receipt",
    },
    "product_idea": {
        "id": "operand.product_idea",
        "name": "Product Idea",
        "parent_operand": "strategy",
        "description": "A product concept, user value hypothesis, or buildable product proposal.",
        "user_prompt": "The product idea is...",
        "receipt_type": "product_idea_receipt",
    },
    "feature": {
        "id": "operand.feature",
        "name": "Feature",
        "parent_operand": "product_idea",
        "description": "A product capability, functionality proposal, or implementation candidate.",
        "user_prompt": "We are considering building...",
        "receipt_type": "feature_decision_receipt",
    },
    "icp": {
        "id": "operand.icp",
        "name": "Ideal Customer Profile",
        "parent_operand": "strategy",
        "description": "A target customer, buyer, user profile, or segment definition.",
        "user_prompt": "Our ideal customer is...",
        "receipt_type": "icp_audit_receipt",
    },
    "offer": {
        "id": "operand.offer",
        "name": "Offer",
        "parent_operand": "strategy",
        "description": "A package, value proposition, deal structure, or customer-facing proposal.",
        "user_prompt": "The offer is...",
        "receipt_type": "offer_audit_receipt",
    },
    "pricing_model": {
        "id": "operand.pricing_model",
        "name": "Pricing Model",
        "parent_operand": "offer",
        "description": "A monetization, subscription, fee, packaging, or revenue model.",
        "user_prompt": "We plan to charge...",
        "receipt_type": "pricing_model_receipt",
    },
    "experiment": {
        "id": "operand.experiment",
        "name": "Experiment",
        "parent_operand": "workflow",
        "description": "A test, validation plan, pilot, or measurement design.",
        "user_prompt": "We want to test...",
        "receipt_type": "experiment_design_receipt",
    },
    "hire": {
        "id": "operand.hire",
        "name": "Hire",
        "parent_operand": "decision",
        "description": "A hiring, role, candidate, team expansion, or people decision.",
        "user_prompt": "We are considering hiring...",
        "receipt_type": "hire_decision_receipt",
    },
    "workflow": {
        "id": "operand.workflow",
        "name": "Workflow",
        "parent_operand": "work_object",
        "description": "A repeated process, procedure, operating routine, or pipeline.",
        "user_prompt": "The process is...",
        "receipt_type": "workflow_audit_receipt",
    },
    "agent_plan": {
        "id": "operand.agent_plan",
        "name": "Agent Plan",
        "parent_operand": "workflow",
        "description": "An agent action plan, automation plan, or autonomous execution proposal.",
        "user_prompt": "The agent is about to...",
        "receipt_type": "agent_plan_receipt",
    },
    "roadmap_item": {
        "id": "operand.roadmap_item",
        "name": "Roadmap Item",
        "parent_operand": "feature",
        "description": "A product, engineering, or business item being prioritized, delayed, shipped, or removed.",
        "user_prompt": "We are prioritizing...",
        "receipt_type": "roadmap_decision_receipt",
    },
    "customer_feedback": {
        "id": "operand.customer_feedback",
        "name": "Customer Feedback",
        "parent_operand": "evidence",
        "description": "A user quote, customer request, support message, interview note, or usage signal that may inform a decision.",
        "user_prompt": "A customer said...",
        "receipt_type": "feedback_synthesis_receipt",
    },
    "memo": {
        "id": "operand.memo",
        "name": "Memo",
        "parent_operand": "strategy",
        "description": "A written artifact containing claims, reasoning, options, recommendations, or decisions.",
        "user_prompt": "The memo says...",
        "receipt_type": "memo_audit_receipt",
    },
    "meeting_agenda": {
        "id": "operand.meeting_agenda",
        "name": "Meeting Agenda",
        "parent_operand": "workflow",
        "description": "A planned conversation that should produce decisions, actions, owners, and receipts.",
        "user_prompt": "The meeting agenda is...",
        "receipt_type": "meeting_protocol_receipt",
    },
    "resource_allocation": {
        "id": "operand.resource_allocation",
        "name": "Resource Allocation",
        "parent_operand": "decision",
        "description": "A decision about where to allocate money, time, attention, headcount, compute, or capacity.",
        "user_prompt": "We need to allocate...",
        "receipt_type": "resource_allocation_receipt",
    },
    "fundraising_narrative": {
        "id": "operand.fundraising_narrative",
        "name": "Fundraising Narrative",
        "parent_operand": "memo",
        "description": "An investor-facing story about market, product, traction, timing, team, and upside.",
        "user_prompt": "Our fundraising narrative is...",
        "receipt_type": "fundraising_narrative_receipt",
    },
    "partnership": {
        "id": "operand.partnership",
        "name": "Partnership",
        "parent_operand": "strategic_bet",
        "description": "A proposed collaboration, channel, integration, reseller, enterprise, or strategic relationship.",
        "user_prompt": "We are considering a partnership with...",
        "receipt_type": "partnership_decision_receipt",
    },
    "policy": {
        "id": "operand.policy",
        "name": "Policy",
        "parent_operand": "rule_artifact",
        "description": "A broad operating constraint governing permissions, prohibitions, scope, or behavior.",
        "user_prompt": "The policy is...",
        "receipt_type": "policy_audit_receipt",
    },
    "system_prompt": {
        "id": "operand.system_prompt",
        "name": "System Prompt",
        "parent_operand": "policy",
        "description": "A high-authority instruction artifact that governs an agent's behavior, constraints, tone, scope, and tool use.",
        "user_prompt": "The system prompt is...",
        "receipt_type": "system_prompt_audit_receipt",
    },
    "tool_call_plan": {
        "id": "operand.tool_call_plan",
        "name": "Tool Call Plan",
        "parent_operand": "agent_plan",
        "description": "A proposed sequence of external actions, tool calls, API calls, commits, messages, or state changes by an agent.",
        "user_prompt": "The tool call plan is...",
        "receipt_type": "tool_call_plan_receipt",
    },
    "permission_request": {
        "id": "operand.permission_request",
        "name": "Permission Request",
        "parent_operand": "agent_plan",
        "description": "A request for authorization to perform a high-stakes, irreversible, external, or state-changing action.",
        "user_prompt": "The agent is requesting permission to...",
        "receipt_type": "permission_decision_receipt",
    },
    "receipt": {
        "id": "operand.receipt",
        "name": "Receipt",
        "parent_operand": "event_receipt",
        "description": "A prior reasoning receipt, audit trail, decision record, or execution record that can be reviewed, compared, updated, or post-mortemed.",
        "user_prompt": "Review this prior receipt...",
        "receipt_type": "receipt_review_receipt",
    },
    "doctrine": {
        "id": "operand.doctrine",
        "name": "Doctrine",
        "parent_operand": "rule_artifact",
        "description": "A statement of principles, interpretation rules, non-negotiables, or operating philosophy that can be decomposed into policies, standards, protocols, and gates.",
        "user_prompt": "Our doctrine is...",
        "receipt_type": "doctrine_analysis_receipt",
    },
    "general": {
        "id": "operand.general",
        "name": "General",
        "parent_operand": "work_object",
        "description": "A general work object without a more specific detected operand type.",
        "user_prompt": "I am working on...",
        "receipt_type": "general_reasoning_receipt",
    },
}

# Operator-operand compatibility matrix
# Maps operand types to weighted operator relevance (0.0-1.0+)
OPERAND_OPERATOR_MATRIX = {
    "decision": {
        "base120.inversion": 0.95,
        "base120.opportunity_cost": 0.90,
        "base120.expected_value": 0.82,
        "base120.regret_minimization": 0.80,
        "base120.premortem": 0.60,
        "base120.second_order_thinking": 0.72,
        "base120.stakeholder_mapping": 0.68,
    },
    "claim": {
        "base120.first_principles": 0.96,
        "base120.base_rates": 0.92,
        "base120.inversion": 0.86,
        "base120.second_order_thinking": 0.74,
        "base120.pareto": 0.62,
        "base120.stakeholder_mapping": 0.56,
    },
    "strategy": {
        "base120.systems_thinking": 0.95,
        "base120.second_order_thinking": 0.90,
        "base120.inversion": 0.82,
        "base120.optionality": 0.78,
        "base120.first_principles": 0.72,
        "base120.stakeholder_mapping": 0.68,
    },
    "product_idea": {
        "base120.first_principles": 0.92,
        "base120.inversion": 0.86,
        "base120.base_rates": 0.80,
        "base120.stakeholder_mapping": 0.76,
        "base120.pareto": 0.72,
        "base120.expected_value": 0.68,
    },
    "feature": {
        "base120.opportunity_cost": 0.93,
        "base120.pareto": 0.90,
        "base120.premortem": 0.86,
        "base120.stakeholder_mapping": 0.80,
        "base120.systems_thinking": 0.76,
        "base120.inversion": 0.70,
    },
    "icp": {
        "base120.pareto": 0.93,
        "base120.base_rates": 0.90,
        "base120.stakeholder_mapping": 0.84,
        "base120.first_principles": 0.78,
        "base120.inversion": 0.70,
        "base120.systems_thinking": 0.66,
    },
    "offer": {
        "base120.stakeholder_mapping": 0.93,
        "base120.expected_value": 0.90,
        "base120.inversion": 0.84,
        "base120.pareto": 0.78,
        "base120.systems_thinking": 0.74,
        "base120.base_rates": 0.68,
    },
    "pricing_model": {
        "base120.expected_value": 0.94,
        "base120.opportunity_cost": 0.90,
        "base120.second_order_thinking": 0.82,
        "base120.base_rates": 0.80,
        "base120.pareto": 0.74,
        "base120.systems_thinking": 0.68,
    },
    "experiment": {
        "base120.expected_value": 0.93,
        "base120.optionality": 0.88,
        "base120.base_rates": 0.82,
        "base120.pareto": 0.76,
        "base120.first_principles": 0.70,
        "base120.inversion": 0.68,
    },
    "hire": {
        "base120.base_rates": 0.92,
        "base120.inversion": 0.86,
        "base120.stakeholder_mapping": 0.82,
        "base120.regret_minimization": 0.80,
        "base120.expected_value": 0.74,
        "base120.premortem": 0.70,
    },
    "workflow": {
        "base120.systems_thinking": 0.94,
        "base120.pareto": 0.90,
        "base120.inversion": 0.82,
        "base120.premortem": 0.78,
        "base120.second_order_thinking": 0.72,
        "base120.stakeholder_mapping": 0.66,
    },
    "agent_plan": {
        "base120.premortem": 0.95,
        "base120.inversion": 0.90,
        "base120.stakeholder_mapping": 0.82,
        "base120.second_order_thinking": 0.78,
        "base120.systems_thinking": 0.74,
        "base120.optionality": 0.70,
    },
    "roadmap_item": {
        "base120.pareto": 0.96,
        "base120.opportunity_cost": 0.92,
        "base120.expected_value": 0.85,
        "base120.premortem": 0.80,
        "base120.stakeholder_mapping": 0.74,
        "base120.optionality": 0.70,
    },
    "customer_feedback": {
        "base120.pareto": 0.92,
        "base120.base_rates": 0.90,
        "base120.stakeholder_mapping": 0.86,
        "base120.systems_thinking": 0.78,
        "base120.inversion": 0.72,
    },
    "memo": {
        "base120.first_principles": 0.92,
        "base120.inversion": 0.88,
        "base120.second_order_thinking": 0.80,
        "base120.stakeholder_mapping": 0.76,
        "base120.base_rates": 0.72,
    },
    "meeting_agenda": {
        "base120.pareto": 0.90,
        "base120.stakeholder_mapping": 0.86,
        "base120.opportunity_cost": 0.82,
        "base120.expected_value": 0.76,
        "base120.systems_thinking": 0.72,
    },
    "resource_allocation": {
        "base120.opportunity_cost": 0.95,
        "base120.pareto": 0.90,
        "base120.expected_value": 0.86,
        "base120.optionality": 0.80,
        "base120.regret_minimization": 0.77,
        "base120.stakeholder_mapping": 0.68,
    },
    "fundraising_narrative": {
        "base120.first_principles": 0.90,
        "base120.base_rates": 0.86,
        "base120.inversion": 0.82,
        "base120.stakeholder_mapping": 0.78,
        "base120.systems_thinking": 0.74,
        "base120.second_order_thinking": 0.72,
    },
    "partnership": {
        "base120.second_order_thinking": 0.88,
        "base120.optionality": 0.84,
        "base120.premortem": 0.86,
        "base120.stakeholder_mapping": 0.82,
        "base120.expected_value": 0.78,
        "base120.inversion": 0.74,
    },
    "policy": {
        "base120.inversion": 0.92,
        "base120.stakeholder_mapping": 0.86,
        "base120.systems_thinking": 0.80,
        "base120.second_order_thinking": 0.76,
        "base120.premortem": 0.72,
        "base120.first_principles": 0.68,
        "base120.pareto": 0.70,
    },
    "system_prompt": {
        "base120.first_principles": 0.90,
        "base120.inversion": 0.86,
        "base120.premortem": 0.78,
        "base120.stakeholder_mapping": 0.72,
        "base120.systems_thinking": 0.70,
        "base120.optionality": 0.66,
    },
    "tool_call_plan": {
        "base120.premortem": 0.93,
        "base120.inversion": 0.90,
        "base120.stakeholder_mapping": 0.82,
        "base120.optionality": 0.76,
        "base120.systems_thinking": 0.72,
        "base120.second_order_thinking": 0.68,
    },
    "permission_request": {
        "base120.inversion": 0.90,
        "base120.premortem": 0.86,
        "base120.stakeholder_mapping": 0.82,
        "base120.optionality": 0.76,
        "base120.regret_minimization": 0.72,
        "base120.expected_value": 0.68,
    },
    "receipt": {
        "base120.inversion": 0.90,
        "base120.second_order_thinking": 0.84,
        "base120.base_rates": 0.80,
        "base120.systems_thinking": 0.78,
        "base120.premortem": 0.74,
        "base120.regret_minimization": 0.68,
    },
    "doctrine": {
        "base120.first_principles": 0.92,
        "base120.systems_thinking": 0.86,
        "base120.inversion": 0.84,
        "base120.stakeholder_mapping": 0.80,
        "base120.second_order_thinking": 0.78,
        "base120.pareto": 0.70,
    },
    "risk": {
        "base120.inversion": 0.94,
        "base120.premortem": 0.90,
        "base120.systems_thinking": 0.84,
        "base120.second_order_thinking": 0.78,
        "base120.base_rates": 0.72,
        "base120.stakeholder_mapping": 0.66,
    },
    "goal": {
        "base120.first_principles": 0.94,
        "base120.pareto": 0.88,
        "base120.systems_thinking": 0.84,
        "base120.expected_value": 0.78,
        "base120.regret_minimization": 0.74,
        "base120.optionality": 0.68,
    },
    "constraint": {
        "base120.first_principles": 0.92,
        "base120.systems_thinking": 0.88,
        "base120.pareto": 0.82,
        "base120.inversion": 0.78,
        "base120.opportunity_cost": 0.72,
        "base120.stakeholder_mapping": 0.66,
    },
    "evidence": {
        "base120.first_principles": 0.90,
        "base120.base_rates": 0.86,
        "base120.inversion": 0.80,
        "base120.second_order_thinking": 0.74,
    },
    "metric": {
        "base120.pareto": 0.88,
        "base120.base_rates": 0.84,
        "base120.systems_thinking": 0.80,
        "base120.first_principles": 0.76,
        "base120.expected_value": 0.72,
    },
    "option": {
        "base120.opportunity_cost": 0.92,
        "base120.expected_value": 0.90,
        "base120.regret_minimization": 0.86,
        "base120.optionality": 0.82,
        "base120.second_order_thinking": 0.76,
        "base120.inversion": 0.70,
    },
    "tradeoff": {
        "base120.opportunity_cost": 0.92,
        "base120.stakeholder_mapping": 0.86,
        "base120.regret_minimization": 0.82,
        "base120.pareto": 0.76,
        "base120.second_order_thinking": 0.72,
        "base120.systems_thinking": 0.68,
    },
    "dependency": {
        "base120.systems_thinking": 0.92,
        "base120.pareto": 0.88,
        "base120.inversion": 0.82,
        "base120.premortem": 0.76,
        "base120.second_order_thinking": 0.72,
    },
    "stakeholder": {
        "base120.stakeholder_mapping": 0.95,
        "base120.systems_thinking": 0.88,
        "base120.pareto": 0.82,
        "base120.inversion": 0.76,
        "base120.second_order_thinking": 0.70,
        "base120.expected_value": 0.68,
    },
    "trigger": {
        "base120.systems_thinking": 0.90,
        "base120.second_order_thinking": 0.86,
        "base120.inversion": 0.82,
        "base120.pareto": 0.76,
        "base120.premortem": 0.72,
    },
    "general": {
        "base120.inversion": 0.90,
        "base120.second_order_thinking": 0.88,
        "base120.opportunity_cost": 0.84,
        "base120.pareto": 0.80,
        "base120.systems_thinking": 0.76,
        "base120.premortem": 0.72,
    },
}

PROFILE_BOOSTS = {
    "founder": {
        "base120.inversion": 0.08,
        "base120.opportunity_cost": 0.06,
        "base120.optionality": 0.05,
    },
    "builder": {
        "base120.premortem": 0.08,
        "base120.systems_thinking": 0.06,
        "base120.stakeholder_mapping": 0.05,
    },
    "operator": {
        "base120.systems_thinking": 0.05,
        "base120.second_order_thinking": 0.05,
    },
    "team": {
        "base120.stakeholder_mapping": 0.06,
        "base120.systems_thinking": 0.05,
    },
    "consumer": {
        "base120.base_rates": 0.05,
        "base120.first_principles": 0.04,
    },
}

STAKES_BOOSTS = {
    "high": {
        "base120.premortem": 0.12,
        "base120.stakeholder_mapping": 0.10,
        "base120.regret_minimization": 0.08,
    },
    "existential": {
        "base120.premortem": 0.12,
        "base120.stakeholder_mapping": 0.10,
        "base120.regret_minimization": 0.08,
    },
    "irreversible": {
        "base120.optionality": 0.12,
        "base120.regret_minimization": 0.10,
        "base120.premortem": 0.08,
    },
}

# Profile-specific operand prompts
# What users see when selecting an operand type
OPERAND_PROMPTS = {
    "founder": {
        "decision": "I need to decide whether to...",
        "claim": "I believe that...",
        "strategy": "Our strategy is...",
        "product_idea": "The product idea is...",
        "feature": "We are considering building...",
        "icp": "Our ideal customer is...",
        "offer": "The offer is...",
        "pricing_model": "We plan to charge...",
        "experiment": "We want to test...",
        "hire": "We are considering hiring...",
        "roadmap_item": "We are prioritizing...",
        "customer_feedback": "A customer said...",
        "memo": "The memo says...",
        "meeting_agenda": "The meeting agenda is...",
        "resource_allocation": "We need to allocate...",
        "fundraising_narrative": "Our fundraising narrative is...",
        "partnership": "We are considering a partnership with...",
        "policy": "The policy is...",
        "system_prompt": "The system prompt is...",
        "tool_call_plan": "The tool call plan is...",
        "permission_request": "The agent is requesting permission to...",
        "receipt": "Review this prior receipt...",
        "doctrine": "Our doctrine is...",
        "workflow": "The process is...",
        "agent_plan": "The agent is about to...",
    },
    "operator": {
        "decision": "I need to make a decision about...",
        "claim": "The claim is...",
        "strategy": "The strategy is...",
        "product_idea": "The product concept is...",
        "feature": "The feature request is...",
        "icp": "The target customer is...",
        "offer": "The offer terms are...",
        "pricing_model": "The pricing structure is...",
        "experiment": "The experiment design is...",
        "hire": "The hiring decision is...",
        "roadmap_item": "What should we prioritize next?",
        "customer_feedback": "A user reported...",
        "memo": "Review the memo...",
        "meeting_agenda": "The meeting agenda is...",
        "resource_allocation": "How should we allocate resources...",
        "fundraising_narrative": "The fundraising narrative is...",
        "partnership": "We are evaluating a partnership...",
        "policy": "The policy is...",
        "system_prompt": "The system prompt is...",
        "tool_call_plan": "The tool call plan is...",
        "permission_request": "Permission is being requested for...",
        "receipt": "Review this prior decision receipt...",
        "doctrine": "Our doctrine is...",
        "workflow": "The workflow is...",
        "agent_plan": "The agent execution plan is...",
    },
    "builder": {
        "decision": "I need to decide whether to...",
        "claim": "I assert that...",
        "strategy": "The technical strategy is...",
        "product_idea": "The build idea is...",
        "feature": "The feature spec is...",
        "icp": "The user persona is...",
        "offer": "The API/offer is...",
        "pricing_model": "The billing model is...",
        "experiment": "The test scenario is...",
        "hire": "The team expansion is...",
        "roadmap_item": "Priority work is...",
        "customer_feedback": "User feedback says...",
        "memo": "This memo says...",
        "meeting_agenda": "The meeting agenda is...",
        "resource_allocation": "We need to allocate...",
        "fundraising_narrative": "The fundraising narrative is...",
        "partnership": "Potential partnership with...",
        "policy": "The governing policy is...",
        "system_prompt": "The system prompt says...",
        "tool_call_plan": "The tool call sequence is...",
        "permission_request": "Permission is requested for...",
        "receipt": "Review this prior receipt...",
        "doctrine": "Our doctrine is...",
        "workflow": "The CI/CD process is...",
        "agent_plan": "The agent action plan is...",
    },
    "team": {
        "decision": "The team needs to decide...",
        "claim": "The team believes...",
        "strategy": "Our team strategy is...",
        "product_idea": "The team product idea is...",
        "feature": "The team feature proposal is...",
        "icp": "Our team's target customer is...",
        "offer": "The team offer is...",
        "pricing_model": "The team pricing is...",
        "experiment": "The team experiment is...",
        "hire": "The team hiring decision is...",
        "roadmap_item": "Priorities are...",
        "customer_feedback": "Team feedback indicates...",
        "memo": "The team memo says...",
        "meeting_agenda": "The meeting agenda is...",
        "resource_allocation": "Team resource allocation is...",
        "fundraising_narrative": "The fundraising narrative is...",
        "partnership": "The team is reviewing a partnership...",
        "policy": "The policy is...",
        "system_prompt": "The system prompt is...",
        "tool_call_plan": "The tool call plan is...",
        "permission_request": "Permission request is...",
        "receipt": "Review the prior receipt...",
        "doctrine": "Team doctrine is...",
        "workflow": "The team workflow is...",
        "agent_plan": "The team agent plan is...",
    },
    "consumer": {
        "decision": "I need help deciding...",
        "claim": "I think...",
        "strategy": "My plan is...",
        "product_idea": "My idea is...",
        "feature": "I want to build...",
        "icp": "My target customer is...",
        "offer": "My offer is...",
        "pricing_model": "My pricing is...",
        "experiment": "I want to test...",
        "hire": "I need to hire...",
        "roadmap_item": "I am prioritizing...",
        "customer_feedback": "A customer said...",
        "memo": "The memo says...",
        "meeting_agenda": "The agenda is...",
        "resource_allocation": "How should I allocate...",
        "fundraising_narrative": "Our fundraising narrative is...",
        "partnership": "We are considering partnering...",
        "policy": "This policy is...",
        "system_prompt": "The system prompt is...",
        "tool_call_plan": "The tool plan is...",
        "permission_request": "I am requesting permission to...",
        "receipt": "Review this receipt...",
        "doctrine": "My doctrine is...",
        "workflow": "My process is...",
        "agent_plan": "My agent needs to...",
    },
}


def detect_operand(text):
    """
    Detect the operand type from natural language input.

    Returns: {
        "operand_type": str,
        "confidence": float (0-1),
        "matched_keywords": list,
        "matched_phrases": list,
    }
    """
    text_lower = text.lower()
    scores = {}

    for operand_type, patterns in OPERAND_PATTERNS.items():
        score = 0
        matched_keywords = []
        matched_phrases = []

        # Keyword matching
        for kw in patterns["keywords"]:
            if _contains_marker(text_lower, kw):
                score += 1
                matched_keywords.append(kw)

        # Phrase matching (stronger signal)
        for phrase in patterns["phrases"]:
            if _contains_marker(text_lower, phrase):
                score += 3
                matched_phrases.append(phrase)

        # Decision-type boosters
        if operand_type == "claim" and _contains_any_marker(text_lower, ["believe", "think", "claim", "true", "false"]):
            score += 2
        if operand_type == "agent_plan" and _contains_any_marker(text_lower, ["agent is about to", "agent will", "agent plan"]):
            score += 1

        scores[operand_type] = {
            "score": score,
            "matched_keywords": matched_keywords,
            "matched_phrases": matched_phrases,
        }

    # Find best match with deterministic tie-breaks.
    # Score first, then phrase matches, then keyword matches, then stable name.
    if scores:
        best = sorted(
            scores.items(),
            key=lambda item: (
                item[1]["score"],
                len(item[1]["matched_phrases"]),
                len(item[1]["matched_keywords"]),
                item[0],
            ),
        )[-1]
        operand_type = best[0]
        score = best[1]["score"]

        # If no meaningful matches, fall back to general
        if score == 0:
            return {
                "operand_type": "general",
                "confidence": 0.0,
                "matched_keywords": [],
                "matched_phrases": [],
            }

        total_possible = max(1, len(OPERAND_PATTERNS[operand_type]["keywords"]) + len(OPERAND_PATTERNS[operand_type]["phrases"]) * 3)
        confidence = min(1.0, score / max(1, total_possible * 0.3))

        return {
            "operand_type": operand_type,
            "confidence": round(confidence, 3),
            "matched_keywords": best[1]["matched_keywords"],
            "matched_phrases": best[1]["matched_phrases"],
        }

    return {
        "operand_type": "general",
        "confidence": 0.0,
        "matched_keywords": [],
        "matched_phrases": [],
    }


def select_operators_by_operand(operand_type, profile="general", text="", stakes="medium"):
    """
    Select operators based on detected operand type.

    Falls back to text-based selection if operand detection is low confidence.
    """
    # Map matrix entries to weighted operator scores. Keep compatible with v0.1 list
    # and v0.2 dict formats.
    def _to_weighted_ops(matrix_ops):
        scores = {}
        if isinstance(matrix_ops, dict):
            for op_id, score in matrix_ops.items():
                try:
                    scores[op_id] = float(score)
                except (TypeError, ValueError):
                    scores[op_id] = 1.0
            return scores
        if isinstance(matrix_ops, (list, tuple, set)):
            for op_id in matrix_ops:
                if op_id in OPERATORS:
                    scores[op_id] = 1.0
        return scores

    matrix_ops = OPERAND_OPERATOR_MATRIX.get(operand_type, OPERAND_OPERATOR_MATRIX["general"])
    selected_scores = _to_weighted_ops(matrix_ops)
    if not selected_scores:
        selected_scores = _to_weighted_ops(OPERAND_OPERATOR_MATRIX["general"])

    # Lexicon matching (additional signal)
    text_lower = text.lower()
    for phrase, mapping in LEXICON.items():
        if _contains_marker(text_lower, phrase):
            for op_id in mapping["operators"]:
                if op_id in OPERATORS:
                    selected_scores[op_id] = max(selected_scores.get(op_id, 0.0), 1.0)

    # Profile + stakes boosters
    for op_id, boost in PROFILE_BOOSTS.get(profile, {}).items():
        if op_id in OPERATORS:
            selected_scores[op_id] = selected_scores.get(op_id, 0.0) + boost

    for op_id, boost in STAKES_BOOSTS.get(stakes, {}).items():
        if op_id in OPERATORS:
            selected_scores[op_id] = selected_scores.get(op_id, 0.0) + boost

    ranked = sorted(selected_scores.items(), key=lambda item: (-item[1], item[0]))
    selected = [op_id for op_id, _ in ranked if op_id in OPERATORS]
    return selected[:6]


# =============================================================================
# DECISION CLASSIFIER
# =============================================================================

def classify_decision(text):
    """Classify input text into decision type, stakes, reversibility."""
    text_lower = text.lower()

    # Decision type
    if _contains_any_marker(text_lower, ["launch", "ship", "shipping", "release", "deploy"]):
        decision_type = "launch_timing"
    elif _contains_any_marker(text_lower, ["hire", "hiring", "fire", "promote", "team"]):
        decision_type = "personnel"
    elif _contains_any_marker(text_lower, ["buy", "sell", "invest", "budget", "fund"]):
        decision_type = "financial"
    elif _contains_any_marker(text_lower, ["build", "building", "feature", "product", "roadmap"]):
        decision_type = "product"
    elif _contains_any_marker(text_lower, ["strategy", "strategic", "pivot", "direction", "position"]):
        decision_type = "strategic"
    elif _contains_any_marker(text_lower, ["claim", "assert", "believe", "true"]):
        decision_type = "claim_validation"
    else:
        decision_type = "general"

    # Stakes
    stakes_markers = {
        "existential": ["company", "survive", "die", "existential", "life or death"],
        "high": ["major", "significant", "critical", "important", "large", "expensive"],
        "medium": ["moderate", "some", "partial"],
    }
    stakes = "low"
    for level, markers in stakes_markers.items():
        matched = _contains_any_marker(text_lower, markers)
        if matched:
            stakes = level
            break

    # Reversibility
    if _contains_any_marker(text_lower, ["irreversible", "permanent", "cannot undo", "no going back"]):
        reversibility = "irreversible"
    elif _contains_any_marker(text_lower, ["partially", "somewhat reversible", "mostly", "hard to undo"]):
        reversibility = "partially_reversible"
    elif _contains_any_marker(text_lower, ["reversible", "easy to undo", "can change", "pilot"]):
        reversibility = "reversible"
    else:
        reversibility = "unknown"

    return decision_type, stakes, reversibility


def select_operators(text, profile, decision_type, stakes):
    """Select relevant operators based on input and profile."""
    text_lower = text.lower()
    selected = []

    # Lexicon matching
    for phrase, mapping in LEXICON.items():
        if _contains_marker(text_lower, phrase):
            selected.extend(mapping["operators"])

    # Decision-type defaults
    defaults = {
        "launch_timing": ["base120.inversion", "base120.premortem", "base120.second_order_thinking", "base120.optionality"],
        "personnel": ["base120.regret_minimization", "base120.stakeholder_mapping", "base120.expected_value"],
        "financial": ["base120.expected_value", "base120.base_rates", "base120.opportunity_cost"],
        "product": ["base120.first_principles", "base120.pareto", "base120.systems_thinking", "base120.premortem"],
        "strategic": ["base120.first_principles", "base120.second_order_thinking", "base120.regret_minimization", "base120.optionality"],
        "claim_validation": ["base120.first_principles", "base120.base_rates", "base120.inversion"],
        "general": ["base120.inversion", "base120.second_order_thinking", "base120.opportunity_cost"],
    }
    selected.extend(defaults.get(decision_type, defaults["general"]))

    # Stakes boosters
    if stakes in ["high", "existential"]:
        selected.extend(["base120.premortem", "base120.stakeholder_mapping"])

    # Deduplicate and limit
    seen = set()
    unique = []
    for op in selected:
        if op not in seen and op in OPERATORS:
            seen.add(op)
            unique.append(op)
    return unique[:6]


def generate_audit(input_text, profile="general", operand_type=None):
    """
    Run a Free Intelligence Reasoning Audit.

    Args:
        input_text: Decision, claim, idea, or agent plan
        profile: general | founder | operator | builder | team | consumer
        operand_type: Optional override. If None, auto-detect from input.

    Returns: {
        "audit_markdown": str,
        "receipt": dict,
        "operand": dict,
    }
    """
    # Detect operand type
    if operand_type and operand_type in OPERAND_PATTERNS:
        operand_detection = {
            "operand_type": operand_type,
            "confidence": 1.0,
            "matched_keywords": [],
            "matched_phrases": [],
        }
    else:
        operand_detection = detect_operand(input_text)

    detected_operand = operand_detection["operand_type"]
    operand_confidence = operand_detection["confidence"]
    operand_registry = OPERAND_REGISTRY.get(detected_operand, OPERAND_REGISTRY["general"])
    profile_prompt = OPERAND_PROMPTS.get(profile, {}).get(
        detected_operand,
        operand_registry["user_prompt"],
    )

    # Classify decision (stakes, reversibility)
    decision_type, stakes, reversibility = classify_decision(input_text)

    # Select operators based on operand + text + stakes
    operators = select_operators_by_operand(
        detected_operand, profile, input_text, stakes
    )

    # Build model stack details
    model_stack = []
    for op_id in operators:
        op = OPERATORS[op_id]
        vernacular = VERNACULAR.get(profile, VERNACULAR["consumer"])
        prompt = vernacular.get(op["canonical_name"].lower().replace(" ", "_"), op["canonical_name"])
        model_stack.append({
            "operator_id": op_id,
            "operator_name": op["canonical_name"],
            "prompt": prompt,
            "definition": op["definition"],
            "receipt_event": op["receipt_event"],
        })

    # Generate reasoning artifacts (template-based, deterministic)
    hash_input = hashlib.sha256(input_text.encode()).hexdigest()[:16]
    receipt_id = f"rr_{int(time.time())}_{hash_input}"

    # Confidence based on stakes + operator coverage
    confidence = "medium"
    if stakes in ["low", "medium"] and len(operators) >= 4:
        confidence = "high"
    elif stakes in ["existential"] or len(operators) < 3:
        confidence = "low"

    # Add operand metadata to receipt
    operand_meta = {
        "id": operand_registry["id"],
        "name": operand_registry["name"],
        "operand_type": detected_operand,
        "parent_operand": operand_registry["parent_operand"],
        "description": operand_registry["description"],
        "user_prompt": profile_prompt,
        "receipt_type": operand_registry["receipt_type"],
        "operand_confidence": operand_confidence,
        "matched_keywords": operand_detection["matched_keywords"],
        "matched_phrases": operand_detection["matched_phrases"],
    }

    receipt = {
        "receipt_id": receipt_id,
        "event_type": "reasoning_receipt.created",
        "receipt_type": operand_meta["receipt_type"],
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "input_hash": f"sha256:{hashlib.sha256(input_text.encode()).hexdigest()}",
        "profile": profile,
        "decision_type": decision_type,
        "operand": operand_meta,
        "stakes": stakes,
        "reversibility": reversibility,
        "model_stack": [m["operator_id"] for m in model_stack],
        "claims": ["User asserts a decision/claim requiring structured reasoning."],
        "assumptions": [
            "User input is truthful and complete.",
            "Profile selection matches user's role.",
            "Operator set is sufficient for decision type.",
        ],
        "evidence": [],
        "evidence_gaps": ["User did not provide supporting data or context."],
        "counterarguments": [],
        "gates": [
            {
                "gate": "profile_match",
                "status": "passed",
                "rationale": f"Profile '{profile}' selected by user."
            },
            {
                "gate": "operator_coverage",
                "status": "passed" if len(operators) >= 3 else "warning",
                "rationale": f"{len(operators)} operators selected for decision type '{decision_type}'."
            },
            {
                "gate": "stakes_assessment",
                "status": "passed" if stakes != "unknown" else "warning",
                "rationale": f"Stakes assessed as '{stakes}'."
            },
        ],
        "actions": [
            {
                "action": "apply_model_stack",
                "operators": [m["operator_id"] for m in model_stack],
                "status": "recommended",
            },
            {
                "action": "gather_evidence",
                "description": "Collect supporting data for claims and assumptions.",
                "status": "pending",
            },
        ],
        "confidence": confidence,
        "what_would_change_the_answer": [
            "Additional evidence or data supporting claims.",
            "Clarification of reversibility and stakes.",
            "Input from additional stakeholders.",
        ],
        "export_formats": ["markdown", "json"],
    }

    # Markdown audit output
    operand_label = detected_operand.replace("_", " ").title()
    audit_md = f"""# Reasoning Audit — {receipt_id}

## Input
> {input_text}

## Detected Operand
- **ID**: `{operand_meta['id']}`
- **Type**: {operand_label}
- **Receipt Type**: `{operand_meta['receipt_type']}`
- **Parent**: {operand_meta['parent_operand']}
- **Confidence**: {operand_confidence * 100:.0f}%
- **Pattern Match**: {', '.join(operand_detection['matched_phrases'][:3]) or 'heuristic'}

## Decision Profile
- **Type**: {decision_type}
- **Stakes**: {stakes}
- **Reversibility**: {reversibility}
- **User Profile**: {profile}

## Recommended Mental Model Stack
"""
    for m in model_stack:
        audit_md += f"""
### {m['operator_name']}
- **ID**: `{m['operator_id']}`
- **Prompt**: *{m['prompt']}*
- **Definition**: {m['definition']}
"""

    audit_md += f"""
## Strongest Case
Apply the {len(model_stack)} operators above to structure the reasoning, surface hidden assumptions, and identify evidence gaps before committing to action.

## Invalidation Pass
To invalidate this recommendation, provide:
- Evidence that the decision type is misclassified
- Data showing the stakes are lower/higher than assessed
- Proof that reversibility is different
- Additional context that changes operator relevance

## Missing Evidence
- Supporting data for the claims made in the input
- Base rate or reference class statistics
- Stakeholder perspectives not yet gathered
- Historical outcomes of similar decisions

## Risk Map
"""
    if stakes in ["high", "existential"]:
        audit_md += "- **HIGH**: Decision has significant or existential stakes. Pre-mortem and stakeholder mapping are mandatory before proceeding.\n"
    if reversibility == "irreversible":
        audit_md += "- **IRREVERSIBLE**: Decision cannot be undone. Optionality analysis and regret minimization should dominate.\n"
    if len(operators) < 3:
        audit_md += "- **LOW COVERAGE**: Fewer than 3 operators matched. More context may be needed for robust reasoning.\n"
    audit_md += "- **GENERAL**: All reasoning depends on the completeness and accuracy of the input.\n"

    audit_md += f"""
## Next Action
1. Work through each operator in the model stack
2. Gather evidence to fill gaps
3. Re-run audit with additional context
4. Export reasoning receipt for sharing/audit

## Confidence Boundary
**{confidence.upper()}** — This audit provides structured reasoning guidance. It is not a substitute for domain expertise, further research, or operator judgment.

---
*Receipt ID: `{receipt_id}`*
*Generated: {receipt['created_at']}*
"""

    return {
        "audit_markdown": audit_md,
        "receipt": receipt,
        "operand": operand_meta,
    }


def validate_receipt(receipt):
    """Validate a receipt against the canonical schema (simplified, no jsonschema dep)."""
    required = [
        "receipt_id", "event_type", "created_at", "profile",
        "decision_type", "stakes", "reversibility",
        "model_stack", "claims", "assumptions",
        "evidence_gaps", "confidence",
    ]
    errors = []
    for key in required:
        if key not in receipt:
            errors.append(f"Missing required key: {key}")

    if receipt.get("event_type") != "reasoning_receipt.created":
        errors.append("event_type must be 'reasoning_receipt.created'")

    if receipt.get("stakes") not in ["low", "medium", "high", "existential", "unknown"]:
        errors.append("stakes must be one of: low, medium, high, existential, unknown")

    if receipt.get("reversibility") not in ["reversible", "partially_reversible", "irreversible", "unknown"]:
        errors.append("reversibility must be one of: reversible, partially_reversible, irreversible, unknown")

    if receipt.get("confidence") not in ["low", "medium", "high", "unknown"]:
        errors.append("confidence must be one of: low, medium, high, unknown")

    return {"valid": len(errors) == 0, "errors": errors}


# =============================================================================
# CLI
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="Free Intelligence Reasoning Audit Engine v0.1")
    subparsers = parser.add_subparsers(dest="command")
    operand_type_choices = sorted(OPERAND_PATTERNS.keys())

    audit_parser = subparsers.add_parser("audit", help="Run a reasoning audit")
    audit_parser.add_argument("--input", required=True, help="Decision, claim, idea, or agent plan")
    audit_parser.add_argument("--profile", default="general", choices=["general", "founder", "operator", "builder", "team", "consumer"])
    audit_parser.add_argument(
        "--operand",
        default=None,
        choices=operand_type_choices,
        help=f"Override operand type ({', '.join(operand_type_choices)})",
    )
    audit_parser.add_argument("--output", default="both", choices=["markdown", "json", "both"])
    audit_parser.add_argument("--output-file", help="Write output to file")

    op_parser = subparsers.add_parser("operator", help="Show operator details")
    op_parser.add_argument("--id", required=True, help="Operator ID (e.g., base120.inversion)")

    validate_parser = subparsers.add_parser("validate", help="Validate a receipt JSON")
    validate_parser.add_argument("--receipt", required=True, help="Path to receipt JSON file")

    list_parser = subparsers.add_parser("list", help="List all operators")
    list_parser.add_argument("--profile", help="Filter by compatible profile")

    detect_parser = subparsers.add_parser("detect", help="Detect operand type from input")
    detect_parser.add_argument("--input", required=True, help="Text to analyze")

    args = parser.parse_args()

    if args.command == "audit":
        result = generate_audit(args.input, args.profile, args.operand)
        if args.output in ["markdown", "both"]:
            print(result["audit_markdown"])
        if args.output in ["json", "both"]:
            print("\n--- JSON RECEIPT ---\n")
            print(json.dumps(result["receipt"], indent=2))
        if args.output_file:
            with open(args.output_file, "w", encoding="utf-8") as f:
                if args.output == "markdown":
                    f.write(result["audit_markdown"])
                elif args.output == "json":
                    json.dump(result["receipt"], f, indent=2)
                else:
                    f.write(result["audit_markdown"])
                    f.write("\n\n--- JSON RECEIPT ---\n\n")
                    json.dump(result["receipt"], f, indent=2)
            print(f"\nWritten to: {args.output_file}")

    elif args.command == "operator":
        op = OPERATORS.get(args.id)
        if op:
            print(json.dumps(op, indent=2))
        else:
            print(f"Operator not found: {args.id}")
            print(f"Available: {', '.join(OPERATORS.keys())}")

    elif args.command == "validate":
        with open(args.receipt, "r", encoding="utf-8") as f:
            receipt = json.load(f)
        result = validate_receipt(receipt)
        print(json.dumps(result, indent=2))

    elif args.command == "list":
        for op_id, op in OPERATORS.items():
            if args.profile and args.profile not in op.get("compatible_profiles", []):
                continue
            print(f"{op_id}: {op['canonical_name']} [{op['governance_status']}]")

    elif args.command == "detect":
        result = detect_operand(args.input)
        print(json.dumps(result, indent=2))

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
