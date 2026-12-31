from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from .analyzer import BudgetPolicy, analyze_kernel_source
from .markdown import render_markdown_report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Static GPU kernel budget linter")
    parser.add_argument("--source", required=True, help="Path to compute kernel source file")
    parser.add_argument("--budget", help="Optional path to budget policy JSON")
    parser.add_argument("--threads", type=int, help="Optional block thread count override")
    parser.add_argument("--format", choices=["json", "markdown"], default="json")
    parser.add_argument("--output", help="Optional output file path")
    args = parser.parse_args(argv)

    source_file = Path(args.source)
    if not source_file.exists():
        print(f"Source file not found: {source_file}", file=sys.stderr)
        return 2

    policy = BudgetPolicy()
    if args.budget:
        budget_file = Path(args.budget)
        if not budget_file.exists():
            print(f"Budget file not found: {budget_file}", file=sys.stderr)
            return 2
        policy = BudgetPolicy(**json.loads(budget_file.read_text(encoding="utf-8")))

    source_text = source_file.read_text(encoding="utf-8")
    report = analyze_kernel_source(
        source_text=source_text,
        policy=policy,
        source_path=str(source_file),
        threads_per_block_override=args.threads,
    )

    if args.format == "markdown":
        rendered = render_markdown_report(report)
    else:
        payload = {
            "passed": report.passed,
            "source_path": report.source_path,
            "policy_name": report.policy_name,
            "shared_mem_bytes": report.shared_mem_bytes,
            "estimated_registers": report.estimated_registers,
            "detected_block_threads": report.detected_block_threads,
            "findings": [asdict(f) for f in report.findings],
        }
        rendered = json.dumps(payload, indent=2) + "\n"

    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
    print(rendered, end="")

    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
