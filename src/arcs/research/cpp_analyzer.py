"""Parsers for ``gprof``, ``valgrind``, and ``perf`` output.

Used by the research evaluation pipeline to extract structured
performance metrics from raw profiler output. None of these parsers run
the profilers themselves — they only consume the textual reports.
"""

from __future__ import annotations

import re


def parse_gprof_output(report: str) -> dict:
    """Extract the flat-profile section from a ``gprof`` report.

    Returns a dict with one entry per function: ``{"function": str,
    "self_seconds": float, "calls": int}``. Lines that don't match the
    expected layout are skipped silently — gprof reports vary slightly
    between toolchains.
    """
    flat: list[dict] = []
    in_flat = False
    for line in report.splitlines():
        if "% cumulative" in line:
            in_flat = True
            continue
        if in_flat:
            stripped = line.strip()
            if not stripped or stripped.startswith("Call graph"):
                break
            parts = stripped.split()
            if len(parts) < 7:
                continue
            try:
                flat.append(
                    {
                        "self_seconds": float(parts[2]),
                        "calls": int(parts[3]),
                        "function": parts[6],
                    }
                )
            except (ValueError, IndexError):
                continue
    return {"flat_profile": flat}


def parse_valgrind_output(report: str) -> dict:
    """Pull definitely-lost / heap-summary numbers out of a valgrind report."""
    leaks = {
        "definitely_lost": _first_int(report, r"definitely lost: ([\d,]+) bytes"),
        "indirectly_lost": _first_int(report, r"indirectly lost: ([\d,]+) bytes"),
        "possibly_lost": _first_int(report, r"possibly lost: ([\d,]+) bytes"),
        "still_reachable": _first_int(report, r"still reachable: ([\d,]+) bytes"),
    }
    heap = {
        "total_allocs": _first_int(report, r"total heap usage: ([\d,]+) allocs"),
        "total_frees": _first_int(report, r"([\d,]+) frees"),
    }
    return {"leaks": leaks, "heap": heap}


def parse_perf_stat_output(report: str) -> dict:
    """Extract task-clock / cycles / instructions from ``perf stat`` output."""
    keys = ("task-clock", "cycles", "instructions", "branches", "branch-misses")
    out: dict = {}
    for key in keys:
        match = re.search(rf"([\d,\.]+)\s+{re.escape(key)}", report)
        if match:
            out[key] = float(match.group(1).replace(",", ""))
    return out


def _first_int(text: str, pattern: str) -> int | None:
    match = re.search(pattern, text)
    if not match:
        return None
    try:
        return int(match.group(1).replace(",", ""))
    except ValueError:
        return None


__all__ = ["parse_gprof_output", "parse_perf_stat_output", "parse_valgrind_output"]
