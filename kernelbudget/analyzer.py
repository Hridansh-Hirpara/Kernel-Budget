from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class BudgetPolicy:
    profile_name: str = "default"
    max_threads_per_block: int = 1024
    max_shared_mem_bytes: int = 65536
    max_estimated_registers: int = 255
    bank_count: int = 32
    bank_width_bytes: int = 4


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str  # "WARN" | "ERROR"
    message: str
    line: int | None = None


@dataclass(frozen=True)
class LintReport:
    source_path: str
    policy_name: str
    shared_mem_bytes: int
    estimated_registers: int
    detected_block_threads: int | None
    findings: list[Finding] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not any(f.severity == "ERROR" for f in self.findings)


_SHARED_ARRAY_RE = re.compile(
    r"(?:__shared__|var<workgroup>)\s+(?:const\s+)?([a-zA-Z0-9_]+)\s+([a-zA-Z0-9_]+)\s*(?:\[([^\]]+)\])?"
)
_TYPE_SIZES = {
    "float": 4,
    "f32": 4,
    "int": 4,
    "i32": 4,
    "uint": 4,
    "u32": 4,
    "half": 2,
    "f16": 2,
    "double": 8,
    "f64": 8,
    "float2": 8,
    "float4": 16,
    "vec4<f32>": 16,
}


def _parse_dim_product(dims_raw: str | None) -> int:
    if not dims_raw:
        return 1
    parts = [p.strip() for p in dims_raw.split("][")]
    total = 1
    for part in parts:
        part = part.strip("[] ")
        if part.isdigit():
            total *= max(1, int(part))
        else:
            total *= 64
    return total


def analyze_kernel_source(
    source_text: str,
    policy: BudgetPolicy,
    source_path: str = "<memory>",
    threads_per_block_override: int | None = None,
) -> LintReport:
    findings: list[Finding] = []
    lines = source_text.splitlines()

    shared_bytes = 0
    for idx, line in enumerate(lines, start=1):
        match = _SHARED_ARRAY_RE.search(line)
        if match:
            elem_type = match.group(1)
            dims = match.group(3)
            elem_size = _TYPE_SIZES.get(elem_type, 4)
            count = _parse_dim_product(dims)
            shared_bytes += elem_size * count

        if re.search(r"\[[^\]]*\*\s*(32|64)\s*\]", line):
            findings.append(
                Finding(
                    code="KB_STRIDE_BANK_CONFLICT",
                    severity="WARN",
                    message="Potential shared-memory bank conflict from power-of-two/bank-aligned stride.",
                    line=idx,
                )
            )

        if "volatile" in line and ("__shared__" in line or "shared" in line):
            findings.append(
                Finding(
                    code="KB_VOLATILE_SHARED",
                    severity="WARN",
                    message="Volatile qualifier on shared memory can inhibit compiler register promotion.",
                    line=idx,
                )
            )

    # Heuristic register estimate based on arithmetic ops + loop depth
    fma_hits = len(re.findall(r"(fma|mad|ffma|__fmul_rn)", source_text))
    arith_ops = len(re.findall(r"[+\-*/]=?", source_text))
    estimated_regs = min(255, max(16, 16 + (arith_ops // 8) + (fma_hits * 2)))

    detected_threads = threads_per_block_override
    if detected_threads is None:
        launch_bounds = re.search(r"__launch_bounds__\(\s*(\d+)", source_text)
        if launch_bounds:
            detected_threads = int(launch_bounds.group(1))

    if shared_bytes > policy.max_shared_mem_bytes:
        findings.append(
            Finding(
                code="KB_SHARED_BUDGET_EXCEEDED",
                severity="ERROR",
                message=f"Shared memory {shared_bytes}B exceeds budget {policy.max_shared_mem_bytes}B.",
            )
        )

    if estimated_regs > policy.max_estimated_registers:
        findings.append(
            Finding(
                code="KB_REG_BUDGET_EXCEEDED",
                severity="ERROR",
                message=f"Estimated registers {estimated_regs} exceeds budget {policy.max_estimated_registers}.",
            )
        )

    if detected_threads is not None and detected_threads > policy.max_threads_per_block:
        findings.append(
            Finding(
                code="KB_BLOCK_THREADS_EXCEEDED",
                severity="ERROR",
                message=f"Block threads {detected_threads} exceeds budget {policy.max_threads_per_block}.",
            )
        )

    return LintReport(
        source_path=source_path,
        policy_name=policy.profile_name,
        shared_mem_bytes=shared_bytes,
        estimated_registers=estimated_regs,
        detected_block_threads=detected_threads,
        findings=findings,
    )
