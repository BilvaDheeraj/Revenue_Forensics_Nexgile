"""Build outputs/claims_ledger.json tracing every report number back to script and function."""

from __future__ import annotations

import json
from typing import Any

from . import config as C


def run(_con: Any, results: dict[str, Any]) -> dict[str, Any]:
    """Flatten headline, bridge, and initiative outputs into an auditable claims ledger."""
    C.OUT.mkdir(parents=True, exist_ok=True)
    canon = results["s03"]
    bridge = results["s04"]["canonical"]
    signups = results["s02"]["signups"]

    entries: list[dict[str, Any]] = [
        {"number_key": "headline.q2_revenue", "value": float(canon["q2_revenue"]), "unit": "currency", "script": "s03_revenue_definition.py", "function": "run", "sql_ref": "payments.net_cash_q2"},
        {"number_key": "headline.q3_revenue", "value": float(canon["q3_revenue"]), "unit": "currency", "script": "s03_revenue_definition.py", "function": "run", "sql_ref": "payments.net_cash_q3"},
        {"number_key": "headline.pct_change", "value": float(canon["pct_change"]), "unit": "percent", "script": "s03_revenue_definition.py", "function": "run", "sql_ref": "payments.net_cash_pct"},
        {"number_key": "signups.dedup_pct_change", "value": float(signups["dedup_pct_change"]), "unit": "percent", "script": "s02_verify_claims.py", "function": "run", "sql_ref": "workspaces.signup_dedup"},
        {"number_key": "bridge.total_pp_shown", "value": float(bridge["total_pp_shown"]), "unit": "pp", "script": "s04_bridge.py", "function": "assemble_bridge", "sql_ref": "bridge.total"},
    ]

    for idx, bar in enumerate(bridge["bars"]):
        entries.append(
            {
                "number_key": f"bridge.bars.{idx}.pp_shown",
                "value": float(bar["pp_shown"]),
                "unit": "pp",
                "script": "s04_bridge.py",
                "function": "assemble_bridge",
                "sql_ref": f"bridge.{bar['kind']}.{idx}",
            }
        )

    payload = {"entries": entries}
    (C.OUT / "claims_ledger.json").write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return payload
