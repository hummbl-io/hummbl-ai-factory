"""Unified CLI: python -m hummbl_ai_factory <command>."""

from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(
        prog="hummbl-ai-factory",
        description="HUMMBL AI Factory — extract, classify, queue, propose.",
    )
    parser.add_argument(
        "tool",
        nargs="?",
        choices=("extract", "classify", "greenfield", "proposal-loop", "queue"),
        help="Sub-tool to run",
    )
    parser.add_argument("tool_args", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    if not args.tool:
        parser.print_help()
        return 0

    rest = args.tool_args
    if rest and rest[0] == "--":
        rest = rest[1:]

    if args.tool == "extract":
        from hummbl_ai_factory.extraction_router import main as tool_main
    elif args.tool == "classify":
        from hummbl_ai_factory.nexus_field_classifier import main as tool_main
    elif args.tool == "greenfield":
        from hummbl_ai_factory.greenfield_repo_template import main as tool_main
    elif args.tool == "proposal-loop":
        from hummbl_ai_factory.proposal_loop import main as tool_main
    else:
        from hummbl_ai_factory.ai_factory_scheduler import main as tool_main

    sys.argv = [f"hummbl-ai-factory {args.tool}", *rest]
    tool_main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
