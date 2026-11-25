"""Single-command reproducible pipeline entry point: python analysis/run_all.py."""

from __future__ import annotations

import argparse
import ctypes
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

_ROOT = str(Path(__file__).resolve().parents[1])
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from analysis import (
    config as C,
    db,
    s00_recon,
    s01_data_quality,
    s02_verify_claims,
    s03_revenue_definition,
    s04_bridge,
    s05_onboarding,
    s06_price_europe,
    s07_referrals,
    s08_claims_ledger,
    s09_numbers,
    s10_build_sqlite,
)


def _peak_memory_mb() -> int:
    """Measure peak resident memory cleanly using stdlib on Windows or Unix."""
    if os.name == "nt":
        from ctypes import wintypes

        class _MemCounters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(_MemCounters), wintypes.DWORD]
        psapi.GetProcessMemoryInfo.restype = wintypes.BOOL

        counters = _MemCounters()
        counters.cb = ctypes.sizeof(_MemCounters)
        proc = kernel32.GetCurrentProcess()
        if psapi.GetProcessMemoryInfo(proc, ctypes.byref(counters), counters.cb):
            return int(counters.PeakWorkingSetSize // (1024 * 1024))
        return 0
    import resource  # Unix only

    return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024)


def _git_short_commit() -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(C.ROOT),
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        return out or "uncommitted"
    except Exception:
        return "unknown"


def _write_environment() -> None:
    C.OUT.mkdir(parents=True, exist_ok=True)
    pkgs = {}
    for name in ("pandas", "numpy", "duckdb"):
        try:
            pkgs[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            pkgs[name] = "not-installed"
    env = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "packages": pkgs,
    }
    (C.OUT / "environment.json").write_text(json.dumps(env, indent=2, sort_keys=True), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Nexgile System Test Q2 reproducible analysis pipeline.")
    parser.add_argument("--recon-only", action="store_true", help="Run Phase 1 read-only reconnaissance (s00) only.")
    args = parser.parse_args()

    t_start = time.time()
    _write_environment()

    try:
        con = db.connect()
    except (FileNotFoundError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    results: dict[str, Any] = {"git_commit": _git_short_commit()}
    try:
        results["s00"] = s00_recon.run(con, results)
        if args.recon_only:
            print("Phase 1 recon complete -> outputs/recon.json")
            return 0

        steps = (
            ("s01", s01_data_quality),
            ("s02", s02_verify_claims),
            ("s03", s03_revenue_definition),
            ("s05", s05_onboarding),
            ("s06", s06_price_europe),
            ("s07", s07_referrals),
            ("s04", s04_bridge),
            ("s08", s08_claims_ledger),
        )
        for key, mod in steps:
            t0 = time.time()
            results[key] = mod.run(con, results)
            print(f"{key:6s} {time.time() - t0:6.2f}s")

        results["peak_mb"] = _peak_memory_mb()
        results["runtime_min"] = round((time.time() - t_start) / 60.0, 2)
        if results["peak_mb"] > 3500:
            raise MemoryError(f"Peak memory {results['peak_mb']} MB exceeded 3500 MB threshold")

        results["s09"] = s09_numbers.run(con, results)
        results["s10"] = s10_build_sqlite.run(con, results)
        print(f"DONE in {time.time() - t_start:.2f}s | peak memory {results['peak_mb']} MB")
        return 0
    finally:
        con.close()


if __name__ == "__main__":
    raise SystemExit(main())
