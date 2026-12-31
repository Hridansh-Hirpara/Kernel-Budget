from pathlib import Path

from kernelbudget.analyzer import BudgetPolicy, analyze_kernel_source
from kernelbudget.markdown import render_markdown_report


def test_sample_kernel_passes_default_budget():
    source = Path("examples/tiled_matmul.hip").read_text(encoding="utf-8")
    report = analyze_kernel_source(source, BudgetPolicy(), source_path="examples/tiled_matmul.hip")
    assert report.shared_mem_bytes == 2048
    assert report.passed is True


def test_shared_memory_budget_violation_fails():
    kernel = "__shared__ float big_tile[32768];\n"
    policy = BudgetPolicy(max_shared_mem_bytes=16384)
    report = analyze_kernel_source(kernel, policy)
    assert report.passed is False
    assert any(f.code == "KB_SHARED_BUDGET_EXCEEDED" for f in report.findings)


def test_stride_warning_and_markdown_output():
    kernel = "float v = buf[tid * 32];\n"
    report = analyze_kernel_source(kernel, BudgetPolicy())
    assert any(f.code == "KB_STRIDE_BANK_CONFLICT" for f in report.findings)
    md = render_markdown_report(report)
    assert "KB_STRIDE_BANK_CONFLICT" in md
