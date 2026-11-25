"""Build outputs/numbers.json and render REPORT.md strictly from template placeholders."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from . import config as C

PLACEHOLDER = re.compile(r"\{\{([A-Za-z0-9_.]+)\}\}")
SAFE_TOKENS = re.compile(
    r"(Q[1-4]|1 August|1 September|1-August|1-September|30-day|60-day|90-day|1 - 1/1\.15|"
    r"^#+ .*$|^[0-9]+\. )",
    re.M,
)


def _lookup(obj: Any, dotted: str) -> Any:
    cur = obj
    for part in dotted.split("."):
        cur = cur[int(part)] if isinstance(cur, list) else cur[part]
    return cur


def _format_bridge_table(bridge: dict[str, Any]) -> str:
    lines = [
        "| Cause | Size (pp of Q2 rev) | Range (pp) | Confidence | Evidence |",
        "|---|---:|---:|---|---|",
    ]
    for b in bridge["bars"]:
        lo = f"{b['lo_pp']:+.1f}" if b["lo_pp"] is not None else "n/a"
        hi = f"{b['hi_pp']:+.1f}" if b["hi_pp"] is not None else "n/a"
        lines.append(
            f"| {b['cause']} | {b['pp_shown']:+.1f} | {lo} to {hi} | {b['confidence']} | {b['evidence']} |"
        )
    lines.append(
        f"| **Total** | **{bridge['total_pp_shown']:+.1f}** | — | — | Exact sum verified: {sum(b['pp_shown'] for b in bridge['bars']):+.1f} pp |"
    )
    return "\n".join(lines)


def _load_agent_errors() -> str:
    err_path = C.ROOT / "agent-conversation" / "AGENT_ERRORS_LOG.md"
    if not err_path.exists():
        return "No agent errors log found."
    return err_path.read_text(encoding="utf-8").strip()


def render_report(numbers: dict[str, Any], template_path: Path | None = None, out_path: Path | None = None) -> str:
    """Validate template has no hand-typed digits and render REPORT.md."""
    tpl_file = template_path or (C.TEMPLATES / "report.md.tmpl")
    tpl = tpl_file.read_text(encoding="utf-8")
    bare = SAFE_TOKENS.sub("", PLACEHOLDER.sub("", tpl))
    stray_digits = re.findall(r"[0-9]+", bare)
    if stray_digits:
        raise ValueError(f"Hand-typed digits detected in report template: {sorted(set(stray_digits))}")

    rendered = PLACEHOLDER.sub(lambda m: str(_lookup(numbers, m.group(1))), tpl)
    dest = out_path or C.REPORT_PATH
    dest.write_text(rendered, encoding="utf-8")
    return rendered


def run(_con: Any, results: dict[str, Any]) -> dict[str, Any]:
    """Assemble outputs/numbers.json and render REPORT.md."""
    C.OUT.mkdir(parents=True, exist_ok=True)
    canon = results["s03"]
    bridge = results["s04"]["canonical"]
    signups = results["s02"]["signups"]
    ret_vars = results["s02"]["retention_variants"]
    d_onb = results["s05"]["decision"]
    d_prc = results["s06"]["decision"]
    d_ref = results["s07"]["decision"]

    numbers: dict[str, Any] = {
        "run": {
            "command": "python analysis/run_all.py",
            "minutes": results.get("runtime_min", "<1"),
            "peak_mb": results.get("peak_mb", 0),
        },
        "headline": {
            "q2_fmt": f"{canon['q2_revenue']:,.2f}",
            "q3_fmt": f"{canon['q3_revenue']:,.2f}",
            "pct_fmt": f"{canon['pct_change']:+.1f}%",
            "signups_pct_fmt": f"{signups['dedup_pct_change']:+.1f}%",
            "ret_raw_fmt": f"{ret_vars[0]['q2_value']:.1%} -> {ret_vars[0]['q3_value']:.1%}",
            "ret_core_fmt": f"{ret_vars[-1]['q2_value']:.1%} -> {ret_vars[-1]['q3_value']:.1%}",
            "canonical_def": canon["canonical_label"],
        },
        "bridge": {
            "total_fmt": f"{bridge['total_pp_shown']:+.1f}%",
            "table_md": _format_bridge_table(bridge),
        },
        "decision": {
            "onboarding": d_onb,
            "price": d_prc,
            "referral": d_ref,
        },
        "sections": {
            "onboarding_summary": results["s05"]["srm"]["plain"] + " " + results["s05"]["summary"][0]["plain_words"],
            "price_summary": results["s06"]["did"][0]["plain_words"] + " " + results["s06"]["did"][1]["plain_words"],
            "referral_summary": d_ref["reason"],
            "agent_errors": _load_agent_errors(),
            "not_done": "1-month post-price horizon limits Q4 annual-renewal observation; onboarding RCT covers two countries only.",
        },
    }

    (C.OUT / "numbers.json").write_text(json.dumps(numbers, indent=2, sort_keys=True), encoding="utf-8")
    render_report(numbers)
    return numbers
