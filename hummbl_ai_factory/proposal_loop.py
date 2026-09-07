"""Proposal background loop orchestrator (restored from founder-mode).

Runs a tick loop that:
  1. (Push) Scan for new proposals, run self-review, append to index, request peer review.
  2. (Pull) Check bus for peer review responses, track approval status.
  3. (Act) When approved, finalize as ADR/PRD, update index.
  4. (Verify) Validate the final artifact, post completion to bus.

Bus writer and kill-switch are optional. Missing dependencies degrade to
log-only no-ops so this package stays stdlib-importable.

Usage:
  python -m hummbl_ai_factory.proposal_loop          # run loop until killed
  python -m hummbl_ai_factory.proposal_loop --once   # single tick, print result, exit
  python -m hummbl_ai_factory.proposal_loop --status # print loop state, exit
  python -m hummbl_ai_factory.proposal_loop --pending # list pending proposals, exit
"""

from __future__ import annotations

import json
import logging
import os
import sys
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

log = logging.getLogger(__name__)

from hummbl_ai_factory.proposal_harness import (
    ProposalHarness,
    ProposalMetadata,
    ProposalState,
    ProposalType,
)

_LOOP_IDENTITY = os.environ.get("PROPOSAL_LOOP_IDENTITY", "proposal-loop")

try:
    from founder_mode.bus.bus_writer import post_message as _post_message  # type: ignore
    HAS_BUS_WRITER = True
except ImportError:
    try:
        from hummbl_bus.writer import post_message as _post_message  # type: ignore
        HAS_BUS_WRITER = True
    except ImportError:
        HAS_BUS_WRITER = False
        _post_message = None  # type: ignore

try:
    from founder_mode.cognition.ledger_writer import post_entry  # type: ignore
    from founder_mode.cognition.models import LedgerEntry, LedgerEntryType, LedgerScope  # type: ignore
    HAS_LEDGER = True
except ImportError:
    HAS_LEDGER = False
    post_entry = None  # type: ignore
    LedgerEntry = LedgerEntryType = LedgerScope = None  # type: ignore

try:
    from founder_mode.services.kill_switch_core import (  # type: ignore
        KillSwitchMode,
        get_kill_switch_core,
    )
    HAS_KILL_SWITCH = True
except ImportError:
    try:
        from hummbl_governance.kill_switch import KillSwitchMode, KillSwitch  # type: ignore
        HAS_KILL_SWITCH = True

        def get_kill_switch_core(state_dir):  # type: ignore
            return KillSwitch(state_dir=state_dir)
    except ImportError:
        HAS_KILL_SWITCH = False
        KillSwitchMode = None  # type: ignore
        get_kill_switch_core = None  # type: ignore


@dataclass
class LoopConfig:
    repo_root: Path
    bus_path: Path
    state_dir: Path
    cognition_dir: Path
    tick_seconds: int = 300
    max_proposals_per_hour: int = 5
    active_hours_start: int = 8
    active_hours_end: int = 22
    log_level: str = "INFO"
    default_reviewers: list[str] = field(default_factory=lambda: ["codex", "gemini", "apex"])

    @classmethod
    def from_env(cls) -> "LoopConfig":
        repo_root = Path(os.environ.get("PROPOSAL_LOOP_REPO_ROOT", Path.cwd()))
        return cls(
            repo_root=repo_root,
            bus_path=Path(
                os.environ.get(
                    "PROPOSAL_LOOP_BUS_PATH",
                    str(repo_root / "_state/coordination/messages.tsv"),
                )
            ),
            state_dir=Path(
                os.environ.get("PROPOSAL_LOOP_STATE_DIR", str(repo_root / "_state/proposal_loop"))
            ),
            cognition_dir=Path(
                os.environ.get(
                    "PROPOSAL_LOOP_COGNITION_DIR",
                    str(repo_root / "_state/cognition"),
                )
            ),
            tick_seconds=int(os.environ.get("PROPOSAL_LOOP_TICK_SECONDS", "300")),
            max_proposals_per_hour=int(os.environ.get("PROPOSAL_LOOP_MAX_PROPOSALS_PER_HOUR", "5")),
            active_hours_start=int(os.environ.get("PROPOSAL_LOOP_ACTIVE_HOURS_START", "8")),
            active_hours_end=int(os.environ.get("PROPOSAL_LOOP_ACTIVE_HOURS_END", "22")),
            log_level=os.environ.get("PROPOSAL_LOOP_LOG_LEVEL", "INFO"),
        )


@dataclass
class LoopState:
    last_tick_id: str = ""
    last_tick_ts: str = ""
    proposals_processed_this_hour: int = 0
    proposal_budget_hour_window: str | None = None
    tick_count: int = 0
    proposals_finalized: int = 0
    last_action_fingerprint: str = ""


def _state_file(state_dir: Path) -> Path:
    return state_dir / "state.json"


def load_or_init_state(state_dir: Path) -> LoopState:
    path = _state_file(state_dir)
    if not path.exists():
        return LoopState()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return LoopState(
            last_tick_id=str(data.get("last_tick_id", "")),
            last_tick_ts=str(data.get("last_tick_ts", "")),
            proposals_processed_this_hour=int(data.get("proposals_processed_this_hour", 0)),
            proposal_budget_hour_window=data.get("proposal_budget_hour_window"),
            tick_count=int(data.get("tick_count", 0)),
            proposals_finalized=int(data.get("proposals_finalized", 0)),
            last_action_fingerprint=str(data.get("last_action_fingerprint", "")),
        )
    except Exception:
        return LoopState()


def save_state(state: LoopState, state_dir: Path) -> None:
    state_dir.mkdir(parents=True, exist_ok=True)
    path = _state_file(state_dir)
    path.write_text(json.dumps(asdict(state), indent=2), encoding="utf-8")


def _get_kill_switch_mode(repo_root: Path) -> str:
    if not HAS_KILL_SWITCH:
        return "NORMAL"
    try:
        state_dir = repo_root / "state"
        ks = get_kill_switch_core(state_dir=state_dir)
        mode = ks.mode
        return mode.name if hasattr(mode, "name") else str(mode)
    except Exception as exc:
        log.warning("kill switch unavailable: %s", exc)
        return "NORMAL"


def _post_to_bus(
    sender: str,
    recipient: str,
    msg_type: str,
    message: str,
    config: LoopConfig,
) -> None:
    if not HAS_BUS_WRITER or _post_message is None:
        log.debug("bus writer absent; skip post %s %s", msg_type, message[:80])
        return
    try:
        _post_message(
            bus_path=config.bus_path,
            from_id=sender,
            to_id=recipient,
            msg_type=msg_type,
            message=message,
        )
    except Exception as exc:
        log.warning("bus post failed: %s", exc)


def _send_alert(payload: str, config: LoopConfig) -> None:
    _post_to_bus(_LOOP_IDENTITY, "all", "STATUS", f"ALERT: {payload}", config)


def _log_to_ledger(action: str, proposal_id: str, details: str, config: LoopConfig) -> None:
    if not HAS_LEDGER:
        return
    try:
        content = f"proposal_loop action={action} proposal={proposal_id} {details}"
        entry = LedgerEntry.create(
            agent="proposal-loop",
            vendor="anthropic",
            model="loop",
            entry_type=LedgerEntryType.DISCOVERY,
            scope=LedgerScope.PROCESS,
            content=content,
            tags=["proposal-loop", action],
        )
        post_entry(entry)
    except Exception as exc:
        log.warning("ledger log failed: %s", exc)


def _process_proposal(
    proposal_path: Path,
    harness: ProposalHarness,
    config: LoopConfig,
    loop_state: LoopState,
) -> dict:
    metadata = harness._load_metadata(proposal_path)
    if metadata.state == ProposalState.FINALIZED:
        return {"action": "skip", "reason": "already_finalized"}
    if metadata.state == ProposalState.PEER_REVIEW_PENDING:
        return {"action": "skip", "reason": "peer_review_pending"}

    log.info("Running self-review on %s", metadata.proposal_id)
    review_result = harness.run_self_review(proposal_path)

    if review_result.recommendation == "fix_required":
        _send_alert(
            f"Proposal {metadata.proposal_id} requires fixes (P1={review_result.p1_count})",
            config,
        )
        return {"action": "alert", "reason": "fix_required", "p1_count": review_result.p1_count}

    log.info("Appending %s to index", metadata.proposal_id)
    harness.append_to_index(proposal_path, metadata)

    log.info("Requesting peer review for %s", metadata.proposal_id)
    success = harness.request_peer_review(
        proposal_path=proposal_path,
        metadata=metadata,
        reviewers=config.default_reviewers,
    )

    if success:
        loop_state.proposals_processed_this_hour += 1
        _log_to_ledger(
            "peer_review_requested",
            metadata.proposal_id,
            f"reviewers={config.default_reviewers}",
            config,
        )
        return {"action": "peer_review_requested", "reviewers": config.default_reviewers}
    return {"action": "error", "reason": "peer_review_failed"}


def _check_peer_reviews(
    harness: ProposalHarness,
    config: LoopConfig,
    loop_state: LoopState,
) -> list[dict]:
    proposals_dir = harness.repo_root / "docs/proposals"
    if not proposals_dir.exists():
        return []

    finalized = []
    for proposal_path in proposals_dir.glob("PROPOSAL-*.md"):
        metadata = harness._load_metadata(proposal_path)
        if metadata.state not in {
            ProposalState.PEER_REVIEW_PENDING,
            ProposalState.PEER_REVIEW_IN_PROGRESS,
        }:
            continue

        review_status = harness.track_peer_reviews(proposal_path)
        metadata = harness._load_metadata(proposal_path)

        if review_status["status"] == "approved":
            log.info("Finalizing approved proposal: %s", metadata.proposal_id)
            artifact_id = _generate_artifact_id(metadata)
            artifact_path = harness.finalize_as_artifact(
                proposal_path=proposal_path,
                metadata=metadata,
                artifact_id=artifact_id,
            )
            if artifact_path:
                loop_state.proposals_finalized += 1
                _log_to_ledger(
                    "finalized",
                    metadata.proposal_id,
                    f"artifact={artifact_id}",
                    config,
                )
                finalized.append(
                    {
                        "proposal_id": metadata.proposal_id,
                        "artifact_id": artifact_id,
                        "artifact_path": str(artifact_path),
                    }
                )
    return finalized


def _generate_artifact_id(metadata: ProposalMetadata) -> str:
    date_part = metadata.proposal_id.split("-")[1:4] if "-" in metadata.proposal_id else ["2026", "01", "01"]
    date_str = "-".join(date_part)
    slug = "-".join(metadata.title.lower().split()[:5])
    type_prefix = {
        ProposalType.ADR: "ADR",
        ProposalType.SPEC: "SPEC",
        ProposalType.PRD: "PRD",
        ProposalType.REGISTRY: "REGISTRY",
        ProposalType.CATALOG: "CATALOG",
    }.get(metadata.proposal_type, "DOC")
    return f"{type_prefix}-{date_str}-{slug}"


def run_loop(config: LoopConfig) -> None:
    logging.basicConfig(level=getattr(logging, config.log_level, logging.INFO))
    log.info("proposal-loop starting (tick=%ds)", config.tick_seconds)

    loop_state = load_or_init_state(config.state_dir)
    harness = ProposalHarness(repo_root=config.repo_root)

    while True:
        tick_start = time.monotonic()

        ks_mode = _get_kill_switch_mode(config.repo_root)
        if ks_mode in {"HALT_ALL", "EMERGENCY"}:
            log.info("kill switch %s — loop halted for this tick", ks_mode)
            time.sleep(config.tick_seconds)
            continue

        tick_id = datetime.now(timezone.utc).isoformat()
        loop_state.last_tick_id = tick_id
        loop_state.last_tick_ts = tick_id
        loop_state.tick_count += 1

        log.info("tick %d: starting proposal processing", loop_state.tick_count)

        proposals_dir = harness.repo_root / "docs/proposals"
        if proposals_dir.exists():
            for proposal_path in proposals_dir.glob("PROPOSAL-*.md"):
                try:
                    result = _process_proposal(proposal_path, harness, config, loop_state)
                    log.info("proposal %s: action=%s", proposal_path.name, result["action"])
                except Exception as exc:
                    log.warning("proposal %s processing error: %s", proposal_path.name, exc)

        finalized = _check_peer_reviews(harness, config, loop_state)
        if finalized:
            log.info("finalized %d proposals this tick", len(finalized))
            for item in finalized:
                _post_to_bus(
                    _LOOP_IDENTITY,
                    "all",
                    "STATUS",
                    f"FINALIZED: {item['proposal_id']} → {item['artifact_id']}",
                    config,
                )

        _post_to_bus(
            _LOOP_IDENTITY,
            "all",
            "STATUS",
            f"tick={loop_state.tick_count} processed={loop_state.proposals_processed_this_hour} finalized={loop_state.proposals_finalized}",
            config,
        )

        save_state(loop_state, config.state_dir)

        elapsed = time.monotonic() - tick_start
        sleep_for = max(0.0, config.tick_seconds - elapsed)
        time.sleep(sleep_for)


def _run_once(config: LoopConfig) -> None:
    loop_state = load_or_init_state(config.state_dir)
    harness = ProposalHarness(repo_root=config.repo_root)

    print(f"tick_id:  {loop_state.last_tick_id or 'first tick'}")
    print(f"processed: {loop_state.proposals_processed_this_hour}")
    print(f"finalized: {loop_state.proposals_finalized}")

    proposals_dir = harness.repo_root / "docs/proposals"
    if proposals_dir.exists():
        for proposal_path in proposals_dir.glob("PROPOSAL-*.md"):
            metadata = harness._load_metadata(proposal_path)
            print(f"\nproposal: {metadata.proposal_id}")
            print(f"  state: {metadata.state.value}")
            print(f"  title: {metadata.title}")


def _print_status(config: LoopConfig) -> None:
    state = load_or_init_state(config.state_dir)
    print(json.dumps(asdict(state), indent=2))


def _print_pending(config: LoopConfig) -> None:
    harness = ProposalHarness(repo_root=config.repo_root)
    proposals_dir = harness.repo_root / "docs/proposals"

    if not proposals_dir.exists():
        print("(no proposals directory)")
        return

    for proposal_path in proposals_dir.glob("PROPOSAL-*.md"):
        metadata = harness._load_metadata(proposal_path)
        status = "OK" if metadata.state == ProposalState.FINALIZED else "PENDING"
        print(f"{status} {metadata.proposal_id} ({metadata.state.value})")
        print(f"    {metadata.title}")


def main(argv: list[str] | None = None) -> None:
    args = argv if argv is not None else sys.argv[1:]
    config = LoopConfig.from_env()

    if "--status" in args:
        _print_status(config)
    elif "--pending" in args:
        _print_pending(config)
    elif "--once" in args:
        _run_once(config)
    else:
        run_loop(config)


if __name__ == "__main__":
    main()
