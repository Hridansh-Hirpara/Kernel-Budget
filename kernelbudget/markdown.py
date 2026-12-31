from __future__ import annotations

from .analyzer import LintReport


def render_markdown_report(report: LintReport) -> str:
    status = "PASS" if report.passed else "FAIL"
    lines = [
        f"# KernelBudget Report — {status}",
        "",
        f"- **Source:** `{report.source_path}`",
        f"- **Policy:** `{report.policy_name}`",
        f"- **Shared Memory:** `{report.shared_mem_bytes}` bytes",
        f"- **Estimated Registers:** `{report.estimated_registers}`",
        f"- **Detected Block Threads:** `{report.detected_block_threads or 'N/A'}`",
        "",
        "## Findings",
    ]
    if not report.findings:
        lines.append("- None")
    else:
        for f in report.findings:
            loc = f" (line {f.line})" if f.line is not None else ""
            lines.append(f"- **[{f.severity}] `{f.code}`{loc}:** {f.message}")
    return "\n".join(lines) + "\n"
