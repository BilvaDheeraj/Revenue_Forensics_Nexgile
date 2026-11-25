"""Phase 2 data-quality and integrity checks written to outputs/data_quality.json."""

from __future__ import annotations

import json
from typing import Any

from . import config as C
from .schema_helper import resolve_columns
from .stats_utils import srm_check


def _record(
    checks: list[dict[str, Any]],
    area: str,
    check_name: str,
    severity: str,
    rows_affected: int,
    total_rows: int,
    treatment: str,
    evidence_ref: str,
) -> None:
    share = float(rows_affected / total_rows) if total_rows > 0 else 0.0
    checks.append(
        {
            "id": f"dq_{len(checks) + 1:02d}",
            "area": area,
            "check_name": check_name,
            "severity": severity,
            "rows_affected": int(rows_affected),
            "share_affected": round(share, 6),
            "treatment": treatment,
            "evidence_ref": evidence_ref,
        }
    )


def run(con: Any, results: dict[str, Any]) -> dict[str, Any]:
    """Run integrity, orphan, schema-drift, SRM, referral, and currency checks."""
    C.OUT.mkdir(parents=True, exist_ok=True)
    checks: list[dict[str, Any]] = []

    ws_cols = resolve_columns(
        con,
        "workspaces",
        {"id": ("workspace_id", "id"), "signup_at": ("signup_at", "signup_date", "created_at")},
        {"email": ("owner_email", "email"), "is_test": ("is_test", "is_internal", "test_account")},
    )
    pay_cols = resolve_columns(
        con,
        "payments",
        {
            "id": ("payment_id", "id"),
            "ws": ("workspace_id",),
            "amount": ("amount", "amount_cents", "total_amount"),
            "status": ("status",),
            "paid_at": ("paid_at", "created_at", "payment_date"),
        },
        {"sub_id": ("subscription_id",), "kind": ("kind", "type", "payment_type"), "currency": ("currency",)},
    )
    exp_cols = resolve_columns(
        con,
        "experiment",
        {"ws": ("workspace_id",), "arm": ("arm", "variant", "group", "treatment")},
    )
    ref_cols = resolve_columns(
        con,
        "referrals",
        {"ws": ("referred_workspace_id", "workspace_id")},
        {"partner": ("partner_id", "referrer_id"), "payout": ("payout", "payout_amount")},
    )

    ws_total = int(con.execute("SELECT COUNT(*) FROM workspaces").fetchone()[0])
    ws_dups = int(
        con.execute(
            f"SELECT COUNT(*) - COUNT(DISTINCT {ws_cols['id']}) FROM workspaces"
        ).fetchone()[0]
    )
    _record(
        checks,
        "workspaces",
        "Duplicate workspace_id keys",
        "fail" if ws_dups > 0 else "pass",
        ws_dups,
        ws_total,
        "Deduplicate before joins" if ws_dups > 0 else "No action needed",
        "s01_data_quality.py:ws_dups",
    )

    pay_total = int(con.execute("SELECT COUNT(*) FROM payments").fetchone()[0])
    pay_dups = int(
        con.execute(
            f"SELECT COUNT(*) - COUNT(DISTINCT {pay_cols['id']}) FROM payments"
        ).fetchone()[0]
    )
    _record(
        checks,
        "payments",
        "Duplicate payment_id keys",
        "fail" if pay_dups > 0 else "pass",
        pay_dups,
        pay_total,
        "Deduplicate by payment_id" if pay_dups > 0 else "No action needed",
        "s01_data_quality.py:pay_dups",
    )

    orphan_pay = int(
        con.execute(
            f"SELECT COUNT(*) FROM payments p LEFT JOIN workspaces w ON p.{pay_cols['ws']} = w.{ws_cols['id']} "
            f"WHERE w.{ws_cols['id']} IS NULL"
        ).fetchone()[0]
    )
    _record(
        checks,
        "payments",
        "Payments referencing unknown workspaces",
        "warn" if orphan_pay > 0 else "pass",
        orphan_pay,
        pay_total,
        "Inspect & include in reconciliation bucket" if orphan_pay > 0 else "Clean join",
        "s01_data_quality.py:orphan_pay",
    )

    if pay_cols.get("currency"):
        curr_cnt = int(
            con.execute(f"SELECT COUNT(DISTINCT {pay_cols['currency']}) FROM payments").fetchone()[0]
        )
        non_usd = int(
            con.execute(
                f"SELECT COUNT(*) FROM payments WHERE UPPER({pay_cols['currency']}) <> 'USD'"
            ).fetchone()[0]
        )
        _record(
            checks,
            "payments",
            f"Multi-currency transactions ({curr_cnt} currencies)",
            "warn" if curr_cnt > 1 else "pass",
            non_usd,
            pay_total,
            "Verify FX normalization in s03_revenue_definition.py",
            "s01_data_quality.py:currencies",
        )

    exp_total = int(con.execute("SELECT COUNT(*) FROM experiment").fetchone()[0])
    multi_arm = int(
        con.execute(
            f"SELECT COUNT(*) FROM (SELECT {exp_cols['ws']} FROM experiment GROUP BY 1 HAVING COUNT(DISTINCT {exp_cols['arm']}) > 1)"
        ).fetchone()[0]
    )
    _record(
        checks,
        "experiment",
        "Workspaces assigned to multiple arms",
        "fail" if multi_arm > 0 else "pass",
        multi_arm,
        exp_total,
        "Flag contamination; exclude from strict PP sensitivity" if multi_arm > 0 else "Clean assignment",
        "s01_data_quality.py:multi_arm",
    )

    arms = con.execute(
        f"SELECT {exp_cols['arm']}, COUNT(*) FROM experiment GROUP BY 1 ORDER BY 2 DESC"
    ).fetchall()
    if len(arms) >= 2:
        chi2, srm_p, srm_plain = srm_check(int(arms[0][1]), int(arms[1][1]), 0.5)
        _record(
            checks,
            "experiment",
            f"Sample-ratio mismatch check (p={srm_p:.4f})",
            "fail" if srm_p < 0.001 else ("warn" if srm_p < 0.05 else "pass"),
            abs(int(arms[0][1]) - int(arms[1][1])),
            int(arms[0][1]) + int(arms[1][1]),
            srm_plain,
            "s01_data_quality.py:srm_check",
        )

    ref_total = int(con.execute("SELECT COUNT(*) FROM referrals").fetchone()[0])
    ref_dups = int(
        con.execute(
            f"SELECT COUNT(*) - COUNT(DISTINCT {ref_cols['ws']}) FROM referrals"
        ).fetchone()[0]
    )
    _record(
        checks,
        "referrals",
        "Duplicate referred workspaces",
        "warn" if ref_dups > 0 else "pass",
        ref_dups,
        ref_total,
        "Keep earliest referral link per workspace" if ref_dups > 0 else "Unique per workspace",
        "s01_data_quality.py:ref_dups",
    )

    ev_cols = resolve_columns(
        con,
        "events",
        {"name": ("event_name", "event_type", "name", "type"), "ts": ("event_at", "occurred_at", "timestamp", "created_at")},
    )
    year = results.get("year")
    if year:
        new_after_aug = int(
            con.execute(
                f"SELECT COUNT(DISTINCT {ev_cols['name']}) FROM ("
                f"  SELECT {ev_cols['name']}, MIN(CAST({ev_cols['ts']} AS TIMESTAMP)) AS first_seen "
                f"  FROM events GROUP BY 1"
                f") WHERE first_seen >= TIMESTAMP '{year}-08-01 00:00:00'"
            ).fetchone()[0]
        )
        total_ev_names = int(
            con.execute(f"SELECT COUNT(DISTINCT {ev_cols['name']}) FROM events").fetchone()[0]
        )
        _record(
            checks,
            "events",
            "Event names first appearing on/after 1 August",
            "warn" if new_after_aug > 0 else "pass",
            new_after_aug,
            total_ev_names,
            "Exclude post-Aug event types from stable retention metric",
            "s01_data_quality.py:event_schema_drift",
        )

    sub_cols = resolve_columns(
        con,
        "subscriptions",
        {"ws": ("workspace_id",), "start": ("start_at", "start_date", "started_at", "current_period_start")},
        {"end": ("end_at", "end_date", "ended_at", "current_period_end")},
    )
    sub_total = int(con.execute("SELECT COUNT(*) FROM subscriptions").fetchone()[0])
    if sub_cols.get("end"):
        bad_dates = int(
            con.execute(
                f"SELECT COUNT(*) FROM subscriptions WHERE {sub_cols['end']} IS NOT NULL "
                f"AND CAST({sub_cols['end']} AS TIMESTAMP) < CAST({sub_cols['start']} AS TIMESTAMP)"
            ).fetchone()[0]
        )
        _record(
            checks,
            "subscriptions",
            "Subscriptions ending before start date",
            "fail" if bad_dates > 0 else "pass",
            bad_dates,
            sub_total,
            "Flag and exclude invalid intervals from recognized revenue" if bad_dates > 0 else "Valid intervals",
            "s01_data_quality.py:sub_dates",
        )

    tkt_cols = resolve_columns(
        con,
        "tickets",
        {"text": ("body", "text", "description", "message", "subject")},
    )
    tkt_total = int(con.execute("SELECT COUNT(*) FROM tickets").fetchone()[0])
    empty_tkt = int(
        con.execute(
            f"SELECT COUNT(*) FROM tickets WHERE {tkt_cols['text']} IS NULL OR TRIM(CAST({tkt_cols['text']} AS VARCHAR)) = ''"
        ).fetchone()[0]
    )
    _record(
        checks,
        "tickets",
        "Support tickets with empty text",
        "warn" if empty_tkt > 0 else "pass",
        empty_tkt,
        tkt_total,
        "Exclude blank tickets from keyword theme denominators" if empty_tkt > 0 else "All tickets have text",
        "s01_data_quality.py:tickets_empty",
    )

    payload = {"checks": checks, "summary": {"total_checks": len(checks)}}
    (C.OUT / "data_quality.json").write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return payload
