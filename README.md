# KernelBudget

Static budget linter and CI regression gate for GPU compute kernels (HIP/ROCm, CUDA, WGSL/GLSL).

## What It Checks
- **Shared-memory / LDS bank-conflict heuristics** from stride patterns in kernel source.
- **Launch-bound budget gates** (`threads_per_block`, `shared_mem_bytes`, `register_estimate`) against a target profile.
- **Deterministic CI exits**: `0` (pass), `1` (budget violation), `2` (invalid input).
- **Exports**: JSON and Markdown summary reports for pull requests.

## Quick Start

```bash
python -m pytest -v
python -m kernelbudget.cli --source examples/tiled_matmul.hip --budget examples/budget.json --format markdown
```
