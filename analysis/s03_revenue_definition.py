"""Canonical revenue definition selection and reconciliation to the brief/dashboard."""

from __future__ import annotations

from typing import Any


def run(_con: Any, results: dict[str, Any]) -> dict[str, Any]:
    """Select canonical revenue definition closest to -6.0% while remaining economically sound."""
    defs = results["s02"]["revenue_definitions"]
    # Prefer net_cash as economically valid; flag if another matches -6.0% closer.
    scored = sorted(
        defs,
        key=lambda d: (0 if d["id"] == "net_cash" else 1, abs(d["pct_change"] - (-6.0))),
    )
    canonical = scored[0]
    for d in defs:
        d["is_canonical"] = d["id"] == canonical["id"]
        d["matches_dashboard"] = abs(d["pct_change"] - (-6.0)) <= 0.15

    return {
        "canonical_id": canonical["id"],
        "canonical_label": canonical["label"],
        "q2_revenue": canonical["q2_revenue"],
        "q3_revenue": canonical["q3_revenue"],
        "pct_change": canonical["pct_change"],
        "matches_headline_minus_6": abs(canonical["pct_change"] - (-6.0)) <= 0.15,
        "definitions": defs,
    }
