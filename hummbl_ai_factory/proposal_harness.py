#!/usr/bin/env python3
"""
Proposal Harness v1.0
---------------------
Proposal-to-ADR/PRD pipeline with self-review and peer review coordination.

Workflow:
1. Draft PROPOSAL document
2. Run self-review support gate
3. Append to appropriate index
4. Post to bus for peer review
5. Track peer review responses
6. Convert approved proposals to final artifacts (ADRs, PRDs, SPECs)

Design:
- Stdlib-only (Python 3.11+)
- Bus protocol for peer review coordination
- Self-review support gate integration
- Index management (ADR_INDEX, SPEC_INDEX, REGISTRY_INDEX, CATALOG_INDEX)
- State machine: DRAFT → SELF_REVIEW → PEER_REVIEW_PENDING → PEER_REVIEW_IN_PROGRESS → APPROVED → FINALIZED
"""

import json
import logging
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# -- Logging Configuration --
LOG_LEVEL = os.environ.get("PROPOSAL_HARNESS_LOG_LEVEL", "INFO")
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL),
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)
logger = logging.getLogger("ProposalHarness")

# -- Constants --
PROPOSALS_DIR = Path("docs/proposals")
ADR_DIR = Path("docs/governance/adr")
SPEC_DIR = Path("docs/proposals")  # SPECs live in proposals dir
BUS_PATH = Path("_state/coordination/messages.tsv")
PROPOSAL_REVIEW_REQUEST_PREFIX = "PROPOSAL-REVIEW-REQUEST:"
PROPOSAL_REVIEW_RESPONSE_PREFIX = "PROPOSAL-REVIEW-RESPONSE:"
REVIEW_RESPONSE_OUTCOMES = frozenset({"approve", "reject", "comment"})

# Index paths
MASTER_INDEX = Path("docs/MASTER_INDEX.md")
ADR_INDEX = Path("docs/ADR_INDEX.md")
SPEC_INDEX = Path("docs/SPEC_INDEX.md")
REGISTRY_INDEX = Path("docs/REGISTRY_INDEX.md")
CATALOG_INDEX = Path("docs/CATALOG_INDEX.md")
_METADATA_RE = re.compile(
    r"\n<!--\s*\nPROPOSAL_METADATA:\s*(\{.*?\})\s*\n-->\s*$",
    re.DOTALL,
)
_KEY_VALUE_RE = re.compile(r'(\w+)=(".*?"|\S+)')


class ProposalState(Enum):
    """Proposal lifecycle states."""
    DRAFT = "draft"
    SELF_REVIEW = "self_review"
    PEER_REVIEW_PENDING = "peer_review_pending"
    PEER_REVIEW_IN_PROGRESS = "peer_review_in_progress"
    APPROVED = "approved"
    REJECTED = "rejected"
    FINALIZED = "finalized"


class ProposalType(Enum):
    """Target artifact type for proposal."""
    ADR = "adr"
    SPEC = "spec"
    PRD = "prd"
    POLICY = "policy"
    RUNBOOK = "runbook"
    REGISTRY = "registry"
    CATALOG = "catalog"


@dataclass
class ProposalMetadata:
    """Metadata for a proposal."""
    proposal_id: str
    title: str
    author: str
    created_at: str
    state: ProposalState
    proposal_type: ProposalType
    target_index: Optional[Path] = None
    peer_reviewers: List[str] = field(default_factory=list)
    peer_review_comments: List[Dict] = field(default_factory=list)
    self_review_findings: List[Dict] = field(default_factory=list)
    final_artifact_path: Optional[Path] = None


@dataclass
class SelfReviewResult:
    """Result from self-review support gate."""
    protocol_findings: List[Dict]
    evidence_findings: List[Dict]
    operator_intent_findings: List[Dict]
    public_claims_findings: List[Dict]
    p1_count: int
    p2_count: int
    p3_count: int
    recommendation: str  # "proceed", "fix_required", "defer"


class ProposalHarness:
    """Proposal lifecycle management harness."""

    def __init__(self,
                 repo_root: Path = Path.cwd(),
                 proposals_dir: Path = PROPOSALS_DIR):
        self.repo_root = repo_root
        self.proposals_dir = repo_root / proposals_dir
        self.proposals_dir.mkdir(parents=True, exist_ok=True)

    def create_proposal(self,
                       title: str,
                       author: str,
                       proposal_type: ProposalType,
                       content: str,
                       from_agent: str = "hummbl-ai-factory") -> Tuple[Path, ProposalMetadata]:
        """Create a new proposal document.

        Args:
            title: Proposal title
            author: Agent author (canonical name from agent-roster.md)
            proposal_type: Target artifact type
            content: Proposal content (markdown)
            from_agent: Bus identity for the creator

        Returns:
            Tuple of (proposal_path, metadata)
        """
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        proposal_id = f"PROPOSAL-{timestamp}-{self._slugify(title)}"
        proposal_path = self.proposals_dir / f"{proposal_id}.md"

        # Check for existing proposal
        if proposal_path.exists():
            logger.warning(f"Proposal already exists: {proposal_path}")
            return proposal_path, self._load_metadata(proposal_path)

        # Create proposal with header
        header = self._generate_proposal_header(
            proposal_id, title, author, from_agent, proposal_type
        )
        full_content = header + "\n\n" + content

        proposal_path.write_text(full_content)
        logger.info(f"Created proposal: {proposal_path}")

        metadata = ProposalMetadata(
            proposal_id=proposal_id,
            title=title,
            author=author,
            created_at=timestamp,
            state=ProposalState.DRAFT,
            proposal_type=proposal_type,
            target_index=self._get_target_index(proposal_type)
        )

        self._save_metadata(proposal_path, metadata)
        return proposal_path, metadata

    def run_self_review(self, proposal_path: Path) -> SelfReviewResult:
        """Run self-review support gate on a proposal.

        This follows the self-review-support-gate pattern:
        - Protocol grill
        - Evidence grill
        - Operator-intent grill
        - Public-claims grill (if applicable)

        Args:
            proposal_path: Path to proposal markdown file

        Returns:
            SelfReviewResult with findings and recommendation
        """
        logger.info(f"Running self-review on: {proposal_path}")
        content = proposal_path.read_text()

        # Simulate self-review grills (in production, this would call sub-agents)
        protocol_findings = self._protocol_grill(content, proposal_path)
        evidence_findings = self._evidence_grill(content, proposal_path)
        operator_intent_findings = self._operator_intent_grill(content, proposal_path)
        public_claims_findings = self._public_claims_grill(content, proposal_path)

        # Count severities
        all_findings = (
            protocol_findings + evidence_findings +
            operator_intent_findings + public_claims_findings
        )
        p1_count = sum(1 for f in all_findings if f.get("severity") == "P1")
        p2_count = sum(1 for f in all_findings if f.get("severity") == "P2")
        p3_count = sum(1 for f in all_findings if f.get("severity") == "P3")

        # Determine recommendation
        if p1_count > 0:
            recommendation = "fix_required"
        elif p2_count > 3:
            recommendation = "fix_required"
        else:
            recommendation = "proceed"

        result = SelfReviewResult(
            protocol_findings=protocol_findings,
            evidence_findings=evidence_findings,
            operator_intent_findings=operator_intent_findings,
            public_claims_findings=public_claims_findings,
            p1_count=p1_count,
            p2_count=p2_count,
            p3_count=p3_count,
            recommendation=recommendation
        )

        # Update proposal metadata
        metadata = self._load_metadata(proposal_path)
        metadata.state = ProposalState.SELF_REVIEW
        metadata.self_review_findings = [
            {"grill": "protocol", **f} for f in protocol_findings
        ] + [
            {"grill": "evidence", **f} for f in evidence_findings
        ] + [
            {"grill": "operator_intent", **f} for f in operator_intent_findings
        ] + [
            {"grill": "public_claims", **f} for f in public_claims_findings
        ]
        self._save_metadata(proposal_path, metadata)

        logger.info(f"Self-review complete: {recommendation} (P1={p1_count}, P2={p2_count}, P3={p3_count})")
        return result

    def append_to_index(self, proposal_path: Path, metadata: ProposalMetadata) -> bool:
        """Append proposal to appropriate index.

        Args:
            proposal_path: Path to proposal
            metadata: Proposal metadata

        Returns:
            True if appended successfully
        """
        if not metadata.target_index:
            logger.warning(f"No target index for proposal type: {metadata.proposal_type}")
            return False

        index_path = self.repo_root / metadata.target_index
        if not index_path.exists():
            logger.warning(f"Index does not exist: {index_path}")
            return False

        # Read index content
        index_content = index_path.read_text()

        # Check if already in index
        if metadata.proposal_id in index_content:
            logger.info(f"Proposal already in index: {metadata.proposal_id}")
            return True

        # Find the right section to append (simplified - in production, parse properly)
        # For now, append to end before "## Cross-References"
        entry = self._generate_index_entry(metadata)
        updated_content = index_content.replace(
            "## Cross-References",
            f"{entry}\n\n## Cross-References"
        )

        index_path.write_text(updated_content)
        logger.info(f"Appended {metadata.proposal_id} to {index_path}")
        return True

    def request_peer_review(self,
                           proposal_path: Path,
                           metadata: ProposalMetadata,
                           reviewers: List[str],
                           from_agent: str = "hummbl-ai-factory") -> bool:
        """Post to bus requesting peer review.

        Args:
            proposal_path: Path to proposal
            metadata: Proposal metadata
            reviewers: List of agent identities to review
            from_agent: Bus identity for the request

        Returns:
            True if bus post successful
        """
        bus_path = self.repo_root / BUS_PATH
        if not bus_path.exists():
            logger.error(f"Bus path does not exist: {bus_path}")
            return False

        timestamp = datetime.now(timezone.utc).isoformat()
        reviewers_str = ", ".join(reviewers)
        # Handle both absolute and relative paths
        try:
            rel_path = proposal_path.relative_to(self.repo_root)
        except ValueError:
            rel_path = proposal_path  # Use absolute path if not relative
        message = (
            f"{PROPOSAL_REVIEW_REQUEST_PREFIX} "
            f"proposal={metadata.proposal_id} "
            f"reviewers={reviewers_str} "
            f"path={rel_path}"
        )

        # Append to bus (TSV format: timestamp\tfrom\tto\ttype\tmessage)
        bus_entry = f"{timestamp}\t{from_agent}\t{reviewers_str}\tPROPOSAL\t{message}\n"

        try:
            with open(bus_path, "a") as f:
                f.write(bus_entry)

            # Update metadata
            metadata.state = ProposalState.PEER_REVIEW_PENDING
            metadata.peer_reviewers = reviewers
            self._save_metadata(proposal_path, metadata)

            logger.info(f"Posted peer review request to bus for {metadata.proposal_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to post to bus: {e}")
            return False

    def track_peer_reviews(self, proposal_path: Path) -> Dict:
        """Check bus for peer review responses.

        Args:
            proposal_path: Path to proposal

        Returns:
            Dict with review status and comments
        """
        metadata = self._load_metadata(proposal_path)
        bus_path = self.repo_root / BUS_PATH

        if not bus_path.exists():
            return {"status": "no_bus", "comments": []}

        # Read bus and filter for responses to this proposal
        try:
            bus_content = bus_path.read_text()
            proposal_responses = []
            structured_responses = []

            for line in bus_content.strip().split("\n"):
                if not line:
                    continue
                parts = line.split("\t")
                if len(parts) >= 5:
                    timestamp, from_agent, to_agent, msg_type, message = parts[:5]
                    if msg_type not in ["PROPOSAL", "ACK", "REVIEW", "DECISION"]:
                        continue
                    parsed = self._parse_review_response(message)
                    if parsed and parsed.get("proposal") == metadata.proposal_id:
                        response = {
                            "timestamp": timestamp,
                            "from": from_agent,
                            "type": msg_type,
                            "message": message,
                            "structured": True,
                            "outcome": parsed["outcome"],
                            "note": parsed.get("note", ""),
                        }
                        proposal_responses.append(response)
                        structured_responses.append(response)
                    elif metadata.proposal_id in message:
                        proposal_responses.append({
                            "timestamp": timestamp,
                            "from": from_agent,
                            "type": msg_type,
                            "message": message,
                            "structured": False,
                        })

            # Derive approval state from reviewer responses.
            status = "pending"
            reviewer_set = set(metadata.peer_reviewers)
            if structured_responses:
                if reviewer_set:
                    approvals = set()
                    rejections = set()
                    for response in structured_responses:
                        sender = response["from"]
                        if sender not in reviewer_set:
                            continue
                        outcome = response["outcome"]
                        if outcome == "reject":
                            rejections.add(sender)
                        elif outcome == "approve":
                            approvals.add(sender)

                    if rejections:
                        status = "rejected"
                        metadata.state = ProposalState.REJECTED
                    elif approvals and approvals >= reviewer_set:
                        status = "approved"
                        metadata.state = ProposalState.APPROVED
                    else:
                        status = "in_progress"
                        metadata.state = ProposalState.PEER_REVIEW_IN_PROGRESS
                else:
                    status = "in_progress"
            elif proposal_responses:
                status = "found"

            # Update metadata with new comments
            metadata.peer_review_comments = proposal_responses
            self._save_metadata(proposal_path, metadata)

            return {
                "status": status,
                "comments": proposal_responses
            }
        except Exception as e:
            logger.error(f"Failed to read bus: {e}")
            return {"status": "error", "comments": []}

    def finalize_as_artifact(self,
                            proposal_path: Path,
                            metadata: ProposalMetadata,
                            artifact_id: Optional[str] = None) -> Optional[Path]:
        """Convert approved proposal to final artifact (ADR, SPEC, etc.).

        Args:
            proposal_path: Path to proposal
            metadata: Proposal metadata
            artifact_id: Optional artifact ID (e.g., ADR-GOV-003). Auto-generated if None.

        Returns:
            Path to final artifact, or None if conversion failed
        """
        if metadata.state != ProposalState.APPROVED:
            logger.warning(f"Proposal not approved, cannot finalize: {metadata.state}")
            return None

        proposal_content = proposal_path.read_text()

        # Generate artifact ID if not provided
        if not artifact_id:
            artifact_id = self._generate_artifact_id(metadata)

        # Determine target directory
        target_dir = self._get_artifact_dir(metadata.proposal_type)
        target_dir = self.repo_root / target_dir
        target_dir.mkdir(parents=True, exist_ok=True)

        artifact_path = target_dir / f"{artifact_id}.md"

        # Convert proposal to artifact format
        artifact_content = self._convert_to_artifact(
            proposal_content, metadata, artifact_id
        )

        artifact_path.write_text(artifact_content)
        logger.info(f"Created artifact: {artifact_path}")

        # Update metadata
        metadata.state = ProposalState.FINALIZED
        metadata.final_artifact_path = artifact_path
        self._save_metadata(proposal_path, metadata)

        # Update index (remove proposal, add artifact)
        self._update_index_on_finalization(metadata, artifact_id)

        return artifact_path

    # -- Private Helper Methods --

    def _slugify(self, text: str) -> str:
        """Convert text to URL-friendly slug."""
        slug = re.sub(r"[^a-zA-Z0-9-]", "-", text.lower())
        slug = re.sub(r"-{2,}", "-", slug)
        return slug.strip("-")

    def _generate_proposal_header(self,
                                  proposal_id: str,
                                  title: str,
                                  author: str,
                                  from_agent: str,
                                  proposal_type: ProposalType) -> str:
        """Generate proposal markdown header."""
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        return f"""# PROPOSAL | {title}

**ID:** {proposal_id}
**From:** {from_agent}
**To:** all
**Type:** PROPOSAL
**Proposal Type:** {proposal_type.value.upper()}
**Date:** {timestamp}
**Author:** {author}
**Status:** DRAFT

---

"""

    def _generate_index_entry(self, metadata: ProposalMetadata) -> str:
        """Generate index entry for proposal."""
        return f"""| {metadata.proposal_id} | {metadata.title} | {metadata.state.value.upper()} | {metadata.created_at} | {metadata.author} | {metadata.proposal_type.value.upper()} |"""

    def _parse_review_response(self, message: str) -> Optional[Dict[str, str]]:
        """Parse a structured proposal review response message."""
        if not message.startswith(PROPOSAL_REVIEW_RESPONSE_PREFIX):
            return None

        payload = message[len(PROPOSAL_REVIEW_RESPONSE_PREFIX):].strip()
        parsed: Dict[str, str] = {}
        for key, raw_value in _KEY_VALUE_RE.findall(payload):
            value = raw_value[1:-1] if raw_value.startswith('"') and raw_value.endswith('"') else raw_value
            parsed[key] = value

        proposal_id = parsed.get("proposal")
        outcome = parsed.get("outcome", "").lower()
        if not proposal_id or outcome not in REVIEW_RESPONSE_OUTCOMES:
            return None

        parsed["outcome"] = outcome
        return parsed

    def _get_target_index(self, proposal_type: ProposalType) -> Optional[Path]:
        """Get target index path for proposal type."""
        mapping = {
            ProposalType.ADR: ADR_INDEX,
            ProposalType.SPEC: SPEC_INDEX,
            ProposalType.REGISTRY: REGISTRY_INDEX,
            ProposalType.CATALOG: CATALOG_INDEX,
        }
        return mapping.get(proposal_type)

    def _get_artifact_dir(self, proposal_type: ProposalType) -> Path:
        """Get target directory for final artifact."""
        mapping = {
            ProposalType.ADR: ADR_DIR,
            ProposalType.SPEC: SPEC_DIR,
            ProposalType.PRD: Path("docs/prd"),
            ProposalType.POLICY: Path("docs/policy"),
            ProposalType.RUNBOOK: Path("docs/runbooks"),
            ProposalType.REGISTRY: Path("docs/reference"),
            ProposalType.CATALOG: Path("docs/reference"),
        }
        return mapping.get(proposal_type, Path("docs/proposals"))

    def _generate_artifact_id(self, metadata: ProposalMetadata) -> str:
        """Generate artifact ID from proposal metadata."""
        if metadata.proposal_type == ProposalType.ADR:
            # Use next available ADR number (simplified)
            return f"ADR-GOV-003-{self._slugify(metadata.title)}"
        elif metadata.proposal_type == ProposalType.SPEC:
            timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            return f"SPEC-{timestamp}-{self._slugify(metadata.title)}"
        else:
            return f"{metadata.proposal_type.value.upper()}-{self._slugify(metadata.title)}"

    def _convert_to_artifact(self,
                            proposal_content: str,
                            metadata: ProposalMetadata,
                            artifact_id: str) -> str:
        """Convert proposal content to final artifact format."""
        # Remove proposal header, add artifact header
        lines = proposal_content.split("\n")
        artifact_start = 0
        for i, line in enumerate(lines):
            if line.startswith("---") and i > 0:
                artifact_start = i + 1
                break

        content_body = "\n".join(lines[artifact_start:])

        if metadata.proposal_type == ProposalType.ADR:
            header = f"""# {artifact_id}: {metadata.title}

**Status**: ACCEPTED
**Date**: {datetime.now(timezone.utc).strftime("%Y-%m-%d")}
**Author**: {metadata.author}
**Source**: PROPOSAL {metadata.proposal_id}

---

## Context

[Converted from proposal {metadata.proposal_id}]

"""
        else:
            header = f"""# {artifact_id}: {metadata.title}

**Status**: ACTIVE
**Date**: {datetime.now(timezone.utc).strftime("%Y-%m-%d")}
**Author**: {metadata.author}
**Source**: PROPOSAL {metadata.proposal_id}

---

[Converted from proposal {metadata.proposal_id}]

"""

        return header + content_body

    def _update_index_on_finalization(self,
                                     metadata: ProposalMetadata,
                                     artifact_id: str):
        """Update index to reflect proposal → artifact conversion."""
        if not metadata.target_index:
            return

        index_path = self.repo_root / metadata.target_index
        if not index_path.exists():
            return

        # Read and update index (simplified - in production, parse properly)
        index_content = index_path.read_text()

        # Replace proposal entry with artifact entry
        proposal_entry = f"| {metadata.proposal_id} |"
        artifact_entry = f"| {artifact_id} |"

        if proposal_entry in index_content:
            updated_content = index_content.replace(proposal_entry, artifact_entry)
            index_path.write_text(updated_content)
            logger.info(f"Updated index: {metadata.proposal_id} → {artifact_id}")

    # -- Self-Review Grills (Simplified Implementation) --

    def _protocol_grill(self, content: str, path: Path) -> List[Dict]:
        """Protocol grill: check CRAB, bus discipline, approval boundaries."""
        findings = []

        # Check for bus discipline
        if "PROPOSAL" not in content and "STATUS" not in content:
            findings.append({
                "severity": "P2",
                "check": "bus_discipline",
                "message": "Missing bus message type (PROPOSAL or STATUS)"
            })

        # Check for agent identity
        if "From:" not in content and "Author:" not in content:
            findings.append({
                "severity": "P1",
                "check": "agent_identity",
                "message": "Missing agent identity (From: or Author:)"
            })

        return findings

    def _evidence_grill(self, content: str, path: Path) -> List[Dict]:
        """Evidence grill: check factual claims, paths, citations."""
        findings = []

        # Check for file path references
        path_refs = re.findall(r"`[^`]+\.md`", content)
        for ref in path_refs:
            file_path = ref.strip("`")
            if not (self.repo_root / file_path).exists():
                findings.append({
                    "severity": "P2",
                    "check": "file_path",
                    "message": f"Referenced file does not exist: {file_path}"
                })

        return findings

    def _operator_intent_grill(self, content: str, path: Path) -> List[Dict]:
        """Operator-intent grill: check scope, overbuilding, blockers."""
        findings = []

        # Check for clear scope
        if "## Scope" not in content and "## 1. Executive Summary" not in content:
            findings.append({
                "severity": "P3",
                "check": "scope_clarity",
                "message": "Consider adding explicit scope section"
            })

        return findings

    def _public_claims_grill(self, content: str, path: Path) -> List[Dict]:
        """Public-claims grill: check legal, reputational, sourcing risk."""
        findings = []

        # Check for external claims
        if "public" in content.lower() or "external" in content.lower():
            if "## Legal" not in content and "## Risks" not in content:
                findings.append({
                    "severity": "P2",
                    "check": "public_claims_risk",
                    "message": "Public-facing content should include legal/risk assessment"
                })

        return findings

    # -- Metadata Management --

    def _load_metadata(self, proposal_path: Path) -> ProposalMetadata:
        """Load metadata from proposal file."""
        content = proposal_path.read_text(encoding="utf-8")

        title = "Unknown"
        author = "unknown"
        created_at = "2026-01-01"
        proposal_type = ProposalType.ADR

        title_match = re.search(r"^# PROPOSAL \| (.+)$", content, re.MULTILINE)
        if title_match:
            title = title_match.group(1).strip()

        author_match = re.search(r"^\*\*Author:\*\*\s*(.+)$", content, re.MULTILINE)
        if author_match:
            author = author_match.group(1).strip()

        date_match = re.search(r"^\*\*Date:\*\*\s*(.+)$", content, re.MULTILINE)
        if date_match:
            created_at = date_match.group(1).strip()

        type_match = re.search(r"^\*\*Proposal Type:\*\*\s*(.+)$", content, re.MULTILINE)
        if type_match:
            proposal_type_value = type_match.group(1).strip().lower()
            try:
                proposal_type = ProposalType(proposal_type_value)
            except ValueError:
                proposal_type = ProposalType.ADR

        metadata = ProposalMetadata(
            proposal_id=proposal_path.stem,
            title=title,
            author=author,
            created_at=created_at,
            state=ProposalState.DRAFT,
            proposal_type=proposal_type,
            target_index=self._get_target_index(proposal_type),
        )

        metadata_match = _METADATA_RE.search(content)
        if not metadata_match:
            return metadata

        try:
            raw = json.loads(metadata_match.group(1))
        except json.JSONDecodeError:
            return metadata

        state_value = raw.get("state", ProposalState.DRAFT.value)
        type_value = raw.get("proposal_type", proposal_type.value)

        try:
            metadata.state = ProposalState(state_value)
        except ValueError:
            metadata.state = ProposalState.DRAFT

        try:
            metadata.proposal_type = ProposalType(type_value)
        except ValueError:
            metadata.proposal_type = proposal_type

        metadata.proposal_id = raw.get("proposal_id", metadata.proposal_id)
        metadata.peer_reviewers = list(raw.get("peer_reviewers", []))
        metadata.peer_review_comments = list(raw.get("peer_review_comments", []))
        metadata.self_review_findings = list(raw.get("self_review_findings", []))
        final_artifact = raw.get("final_artifact_path")
        metadata.final_artifact_path = Path(final_artifact) if final_artifact else None
        metadata.target_index = self._get_target_index(metadata.proposal_type)
        return metadata

    def _save_metadata(self, proposal_path: Path, metadata: ProposalMetadata):
        """Save metadata to proposal file (append as YAML comment)."""
        content = proposal_path.read_text(encoding="utf-8")
        content = _METADATA_RE.sub("\n", content).rstrip()
        metadata_comment = f"""
<!--
PROPOSAL_METADATA: {json.dumps({
    "proposal_id": metadata.proposal_id,
    "state": metadata.state.value,
    "proposal_type": metadata.proposal_type.value,
    "peer_reviewers": metadata.peer_reviewers,
    "peer_review_comments": metadata.peer_review_comments,
    "self_review_findings": metadata.self_review_findings,
    "final_artifact_path": str(metadata.final_artifact_path) if metadata.final_artifact_path else None
})}
-->
"""
        proposal_path.write_text(f"{content}{metadata_comment}", encoding="utf-8")


def main():
    """CLI entry point for proposal harness."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Proposal harness for proposal-to-ADR/PRD pipeline"
    )
    parser.add_argument(
        "command",
        choices=["create", "self-review", "request-review", "finalize"],
        help="Command to execute"
    )
    parser.add_argument("--title", help="Proposal title")
    parser.add_argument("--author", default="hummbl-ai-factory", help="Proposal author")
    parser.add_argument("--type", default="adr", help="Proposal type (adr, spec, prd, etc.)")
    parser.add_argument("--path", help="Path to proposal file")
    parser.add_argument("--reviewers", help="Comma-separated list of reviewers")
    parser.add_argument("--artifact-id", help="Artifact ID for finalization")

    args = parser.parse_args()

    harness = ProposalHarness()

    if args.command == "create":
        if not args.title:
            print("Error: --title required for create")
            return

        content = input("Enter proposal content (markdown):\n")
        path, metadata = harness.create_proposal(
            title=args.title,
            author=args.author,
            proposal_type=ProposalType(args.type),
            content=content
        )
        print(f"Created proposal: {path}")

    elif args.command == "self-review":
        if not args.path:
            print("Error: --path required for self-review")
            return

        result = harness.run_self_review(Path(args.path))
        print(f"Self-review result: {result.recommendation}")
        print(f"P1: {result.p1_count}, P2: {result.p2_count}, P3: {result.p3_count}")

    elif args.command == "request-review":
        if not args.path or not args.reviewers:
            print("Error: --path and --reviewers required for request-review")
            return

        metadata = harness._load_metadata(Path(args.path))
        success = harness.request_peer_review(
            proposal_path=Path(args.path),
            metadata=metadata,
            reviewers=args.reviewers.split(",")
        )
        print(f"Peer review requested: {success}")

    elif args.command == "finalize":
        if not args.path:
            print("Error: --path required for finalize")
            return

        metadata = harness._load_metadata(Path(args.path))
        metadata.state = ProposalState.APPROVED  # Assume approved for CLI
        artifact_path = harness.finalize_as_artifact(
            proposal_path=Path(args.path),
            metadata=metadata,
            artifact_id=args.artifact_id
        )
        print(f"Finalized artifact: {artifact_path}")


if __name__ == "__main__":
    main()
