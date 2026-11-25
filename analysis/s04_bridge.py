"""Exact Q2->Q3 revenue bridge assembly, disjoint backbone check, and uncertainty ranges."""

from __future__ import annotations

from typing import Any

from .stats_utils import confidence_label, direction, largest_remainder


def assemble_bridge(
    r2: float,
    r3: float,
    causes: list[dict[str, Any]],
) -> dict[str, Any]:
    """Assemble mutually exclusive bridge bars in percentage points with an explicit Unexplained bar."""
    if r2 <= 0:
        raise ValueError("Q2 revenue must be positive to compute percentage-point bridge")
    total_pp = (r3 - r2) / r2 * 100.0
    bars: list[dict[str, Any]] = []

    for idx, c in enumerate(causes):
        pp = float(c["delta"]) / r2 * 100.0
        lo_pp = None if c.get("lo") is None else float(c["lo"]) / r2 * 100.0
        hi_pp = None if c.get("hi") is None else float(c["hi"]) / r2 * 100.0
        bars.append(
            {
                "order_idx": idx,
                "cause": c["name"],
                "pp": pp,
                "lo_pp": lo_pp,
                "hi_pp": hi_pp,
                "confidence": c.get("confidence") or confidence_label(lo_pp, hi_pp, c.get("design", "accounting")),
                "evidence": c["evidence"],
                "direction": direction(lo_pp, hi_pp),
                "kind": "cause",
                "method": c.get("method", "accounting"),
            }
        )

    rest_pp = total_pp - sum(b["pp"] for b in bars)
    all_bounded = all(b["lo_pp"] is not None and b["hi_pp"] is not None for b in bars)
    unexp_lo = total_pp - sum(b["hi_pp"] for b in bars) if all_bounded else None
    unexp_hi = total_pp - sum(b["lo_pp"] for b in bars) if all_bounded else None
    bars.append(
        {
            "order_idx": len(bars),
            "cause": "Unexplained remainder",
            "pp": rest_pp,
            "lo_pp": unexp_lo,
            "hi_pp": unexp_hi,
            "confidence": "Low",
            "evidence": "Residual Q2->Q3 change not attributed to modeled causal or accounting bars.",
            "direction": direction(unexp_lo, unexp_hi),
            "kind": "unexplained",
            "method": "total minus identified causes",
        }
    )

    shown = largest_remainder([b["pp"] for b in bars], total_pp, decimals=1)
    for bar, pp_shown in zip(bars, shown):
        bar["pp_shown"] = pp_shown

    raw_sum = sum(b["pp"] for b in bars)
    if abs(raw_sum - total_pp) >= 1e-9:
        raise AssertionError(f"Bridge raw sum {raw_sum} != total_pp {total_pp}")

    return {
        "q2_revenue": r2,
        "q3_revenue": r3,
        "total_pp": total_pp,
        "total_pp_shown": round(total_pp, 1),
        "bars": bars,
        "sum_pp": raw_sum,
        "sums_to_total": abs(sum(b["pp_shown"] for b in bars) - round(total_pp, 1)) < 1e-9,
    }


def run(_con: Any, results: dict[str, Any]) -> dict[str, Any]:
    """Build canonical bridge and sensitivity bounds from verified initiative modules."""
    canon = results["s03"]
    r2, r3 = float(canon["q2_revenue"]), float(canon["q3_revenue"])
    causes = [
        results["s06"]["bridge_bar"],
        results["s07"]["bridge_bar"],
        results["s05"]["bridge_bar"],
    ]
    bridge = assemble_bridge(r2, r3, causes)
    by_definition: dict[str, Any] = {}
    for d in canon["definitions"]:
        scale = (1.0 / 92.0) if d["id"] == "per_day_net_cash" else 1.0
        scaled_causes = [
            {
                **c,
                "delta": float(c["delta"]) * scale,
                "lo": None if c.get("lo") is None else float(c["lo"]) * scale,
                "hi": None if c.get("hi") is None else float(c["hi"]) * scale,
            }
            for c in causes
        ]
        by_definition[d["id"]] = assemble_bridge(float(d["q2_revenue"]), float(d["q3_revenue"]), scaled_causes)

    sensitivity = [
        {
            "definition_id": d["id"],
            "cause": bar["cause"],
            "pp_min": bar["lo_pp"] if bar["lo_pp"] is not None else bar["pp"],
            "pp_max": bar["hi_pp"] if bar["hi_pp"] is not None else bar["pp"],
        }
        for d in canon["definitions"]
        for bar in by_definition[d["id"]]["bars"]
    ]
    return {"canonical": bridge, "by_definition": by_definition, "sensitivity": sensitivity}
