# DOCTRINE.md — hummbl-ai-factory

**Status:** v0.2.0
**Steward:** HUMMBL Research Institute

## 1. Thesis

hummbl-ai-factory is the canonical routing and classification layer for
governed extraction across the HUMMBL fleet: it determines where extracted
primitives should be scavenge-routed, auto-detects repo field types
(greenfield, brownfield, yellowfield, redfield, blackfield, whitefield,
bluefield, greyfield), manages simulation-queue contracts for AI factory
workloads, and provides a proposal-to-ADR/PRD pipeline with self-review and
peer-review coordination. The core bet is that safe extraction is a routing
problem, not a platform problem: the routing rules, field taxonomy, and
queue contracts should be stdlib-only, dependency-free, and embeddable in
any Python runtime.

Every module here was proven in `hummbl-io/founder-mode` daily production
before extraction. The package is not theoretical; it is the hardened output
of running scavenging operations across a 90+ repo fleet and extracting what
kept the routing decisions correct, auditable, and privacy-preserving. Zero
third-party dependencies mean the routing logic can be audited line-by-line
and will not break from upstream changes.

The extraction router is the spine: primitive type, maturity, sensitivity
tier, and field type form a coherent decision matrix on which routing
targets, metastasis checks, and receipt requirements are built, so that
every extraction is authorized, classified, and reconstructable.

## 2. Conceptual vocabulary

- **Extraction routing** — determining which target host(s) receive an
  extracted primitive based on type, maturity, sensitivity, and field type.
- **Field taxonomy** — the 8-field classification system (greenfield,
  brownfield, yellowfield, redfield, blackfield, whitefield, bluefield,
  greyfield) per `FIELD_TAXONOMY_DOCTRINE_2026-06-18`.
- **Scavenger-Host Doctrine** — the principle that every repo is either a
  source to scavenge from, a target to scavenge to, or both, governed by
  field-type rules.
- **Sensitivity tier** — Base120 (public), Domain120 (domain-specific),
  BaseN (internal), Personal (off-limits). Determines routing constraints.
- **Metastasis rules** — cross-host routing violations that would spread
  material to inappropriate targets (e.g., BaseN material to
  unified-frameworks).
- **λ_aggregate** — weighted extraction quality metric across canonical
  hosts, computed from receipt quality and evidence value.
- **Simulation queue** — contract-governed job lifecycle (enqueue → admit →
  start → complete) with write-lease isolation for scoped-write jobs.
- **Proposal harness** — DRAFT → SELF_REVIEW → PEER_REVIEW → APPROVED →
  FINALIZED pipeline for converting proposals to ADRs, PRDs, and SPECs.
- **BaseN tier classifier** — governance policy as code: classifies every
  tool call into Tier 0 (reads), Tier 1 (writes), Tier 2 (governed
  decisions), or Tier 3 (chains).
- **Free Intelligence router** — reasoning audit engine applying 12
  canonical mental-model operators (first principles, inversion,
  second-order thinking, etc.) to decisions and claims.

## 3. Design principles

1. **Stdlib-only, zero dependencies.** The package runs on Python 3.11+
   with no third-party runtime deps, so it is auditable and
   supply-chain-safe.
2. **Proven before shipped.** Modules are extracted from founder-mode only
   after surviving daily production load.
3. **Privacy-first classification.** Blackfield repos are never scanned by
   name, never recursed, and never reported beyond redacted counts. Privacy
   is absolute.
4. **Routing as policy.** The `CANONICAL_HOSTS`, `ROUTING_RULES`, and
   `METASTASIS_RULES` tables are hard-coded policy, not config. Every
   routing change goes through a PR with CI checks.
5. **Contract-governed queue.** Simulation jobs, receipts, and write leases
   validate against JSON schemas before admission. Invalid payloads are
   rejected, not silently accepted.
6. **Portable paths.** All filesystem roots resolve through environment
   variables (`HUMMBL_PROJECTS_DIR`, `HUMMBL_AGENTS_DIR`). No hardcoded
   machine homes.

## 4. Boundaries

hummbl-ai-factory provides routing, classification, and queue-contract
primitives; it is not an orchestration platform, does not execute
simulations (the worker loop is a stdlib stub), and does not choose which
agent executes a task. It does not define governance invariants (that is
hummbl-governance), though it consumes the field taxonomy and sensitivity
tiers. It does not persist cognitive memory or ledgers of reasoning; it
routes extractions and validates queue contracts. It is Python-only;
TypeScript consumers integrate via a bridge, not by importing this package
directly.

## 5. Open questions

- How should the extraction router handle dynamic host discovery as the
  fleet grows beyond the 10 canonical hosts currently hard-coded?
- Should the field classifier use ML heuristics in addition to the current
  rule-based scoring, or does ML introduce unacceptable opacity?
- What is the right boundary between the simulation-queue contracts and a
  full distributed scheduler (e.g., when should this package hand off to
  a real queue system)?
- How should the proposal harness integrate with external review tools as
  the fleet grows beyond the current bus-based peer-review protocol?
- Should the free-intelligence router's 12 operators be extensible via
  plugin, or is the fixed canon a correctness guarantee?
