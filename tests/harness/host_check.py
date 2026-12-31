"""The host check for large runs: 8 GiB of available memory and 5 GiB of free disk (plan 10.2).

`verify-limits` has its own copy inside the frozen harness. This one is for the other tools:
`production_mutants.py` calls `problem`, and `make profile` runs the file.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import run as harness_run  # noqa: E402


def problem(repo_root: str) -> str | None:
    """Why a large run may not start here, or `None` if it may."""
    available = harness_run.available_memory_bytes()
    if available is None or available < harness_run.PREFLIGHT_MIN_AVAIL_MEM:
        return f"RESOURCE_BUDGET available memory {available} < {harness_run.PREFLIGHT_MIN_AVAIL_MEM}"
    free = harness_run.free_disk_bytes(repo_root)
    if free < harness_run.PREFLIGHT_MIN_FREE_DISK:
        return f"RESOURCE_BUDGET free disk {free} < {harness_run.PREFLIGHT_MIN_FREE_DISK}"
    return None


if __name__ == "__main__":
    found = problem(".")
    if found:
        sys.exit(f"rejected:{found}")
