"""Verify headline claims (-6.0% revenue, +22% sign-ups, 41%->52% retention) across definitions."""

from __future__ import annotations

from typing import Any

from . import config as C
from .schema_helper import infer_year, resolve_columns
from .stats_utils import kitagawa


def _pct_change(q2: float, q3: float) -> float:
    return ((q3 - q2) / q2 * 100.0) if q2 else 0.0


def run(con: Any, results: dict[str, Any]) -> dict[str, Any]:
    """Compute Q2/Q3 revenue, signup, and retention variants without hardcoding dates or FX."""
    year = results.get("year") or infer_year(con)
    results["year"] = year
    q2_s, q2_e = C.quarter_bounds(year, 2)
    q3_s, q3_e = C.quarter_bounds(year, 3)

    pay_cols = resolve_columns(
        con,
        "payments",
        {
            "ws": ("workspace_id",),
            "amount": ("amount", "amount_cents", "total_amount"),
            "status": ("status",),
            "paid_at": ("paid_at", "created_at", "payment_date"),
        },
        {"kind": ("kind", "type", "payment_type"), "currency": ("currency",)},
    )
    ws_cols = resolve_columns(
        con,
        "workspaces",
        {
            "id": ("workspace_id", "id"),
            "signup_at": ("signup_at", "signup_date", "created_at"),
            "country": ("country", "country_code"),
            "plan": ("plan", "plan_tier"),
        },
    )
    ev_cols = resolve_columns(
        con,
        "events",
        {
            "ws": ("workspace_id",),
            "name": ("event_name", "event_type", "name", "type"),
            "ts": ("event_at", "occurred_at", "timestamp", "created_at"),
        },
    )

    amt = pay_cols["amount"]
    ts = pay_cols["paid_at"]
    status = pay_cols["status"]
    kind = pay_cols.get("kind")

    charge_cond = f"LOWER({kind}) IN ('charge','payment','invoice')" if kind else f"{amt} > 0"
    refund_cond = f"LOWER({kind}) IN ('refund','chargeback')" if kind else f"{amt} < 0"

    def _rev_between(expr: str) -> tuple[float, float]:
        q2_val = con.execute(
            f"SELECT COALESCE(SUM({expr}), 0.0) FROM payments "
            f"WHERE CAST({ts} AS TIMESTAMP) >= TIMESTAMP '{q2_s}' AND CAST({ts} AS TIMESTAMP) < TIMESTAMP '{q2_e}'"
        ).fetchone()[0]
        q3_val = con.execute(
            f"SELECT COALESCE(SUM({expr}), 0.0) FROM payments "
            f"WHERE CAST({ts} AS TIMESTAMP) >= TIMESTAMP '{q3_s}' AND CAST({ts} AS TIMESTAMP) < TIMESTAMP '{q3_e}'"
        ).fetchone()[0]
        return float(q2_val), float(q3_val)

    gross_q2, gross_q3 = _rev_between(f"CASE WHEN {charge_cond} AND LOWER({status})='succeeded' THEN ABS({amt}) ELSE 0 END")
    net_q2, net_q3 = _rev_between(
        f"CASE WHEN {charge_cond} AND LOWER({status})='succeeded' THEN ABS({amt}) "
        f"WHEN {refund_cond} AND LOWER({status})='succeeded' THEN -ABS({amt}) ELSE 0 END"
    )
    inc_fail_q2, inc_fail_q3 = _rev_between(
        f"CASE WHEN {charge_cond} THEN ABS({amt}) "
        f"WHEN {refund_cond} THEN -ABS({amt}) ELSE 0 END"
    )

    rev_defs = [
        {
            "id": "net_cash",
            "label": "Net cash collected (succeeded charges minus refunds)",
            "description": "Succeeded charges less succeeded refunds by paid_at timestamp in [quarter_start, quarter_end).",
            "q2_revenue": net_q2,
            "q3_revenue": net_q3,
            "pct_change": _pct_change(net_q2, net_q3),
        },
        {
            "id": "per_day_net_cash",
            "label": "Per-day net cash (Q2=91 days vs Q3=92 days)",
            "description": "Controls for Q3 having 92 calendar days versus 91 in Q2.",
            "q2_revenue": net_q2 / 91.0,
            "q3_revenue": net_q3 / 92.0,
            "pct_change": _pct_change(net_q2 / 91.0, net_q3 / 92.0),
        },
        {
            "id": "gross_cash",
            "label": "Gross cash charges (excluding refunds)",
            "description": "Succeeded charges only; omits refunds/chargebacks.",
            "q2_revenue": gross_q2,
            "q3_revenue": gross_q3,
            "pct_change": _pct_change(gross_q2, gross_q3),
        },
        {
            "id": "gross_incl_failed",
            "label": "Attempted charges less refunds (includes failed)",
            "description": "Includes failed payment attempts; diagnostic check for dashboard SQL bugs.",
            "q2_revenue": inc_fail_q2,
            "q3_revenue": inc_fail_q3,
            "pct_change": _pct_change(inc_fail_q2, inc_fail_q3),
        },
    ]

    su_q2 = int(
        con.execute(
            f"SELECT COUNT(*) FROM workspaces WHERE CAST({ws_cols['signup_at']} AS TIMESTAMP) >= TIMESTAMP '{q2_s}' "
            f"AND CAST({ws_cols['signup_at']} AS TIMESTAMP) < TIMESTAMP '{q2_e}'"
        ).fetchone()[0]
    )
    su_q3 = int(
        con.execute(
            f"SELECT COUNT(*) FROM workspaces WHERE CAST({ws_cols['signup_at']} AS TIMESTAMP) >= TIMESTAMP '{q3_s}' "
            f"AND CAST({ws_cols['signup_at']} AS TIMESTAMP) < TIMESTAMP '{q3_e}'"
        ).fetchone()[0]
    )
    su_dedup_q2 = int(
        con.execute(
            f"SELECT COUNT(DISTINCT {ws_cols['id']}) FROM workspaces WHERE CAST({ws_cols['signup_at']} AS TIMESTAMP) >= TIMESTAMP '{q2_s}' "
            f"AND CAST({ws_cols['signup_at']} AS TIMESTAMP) < TIMESTAMP '{q2_e}'"
        ).fetchone()[0]
    )
    su_dedup_q3 = int(
        con.execute(
            f"SELECT COUNT(DISTINCT {ws_cols['id']}) FROM workspaces WHERE CAST({ws_cols['signup_at']} AS TIMESTAMP) >= TIMESTAMP '{q3_s}' "
            f"AND CAST({ws_cols['signup_at']} AS TIMESTAMP) < TIMESTAMP '{q3_e}'"
        ).fetchone()[0]
    )

    # Retention variants computed inside DuckDB without pulling raw events into pandas.
    ret_sql = f"""
    WITH pre_aug_events AS (
        SELECT {ev_cols['name']} AS ev_name
        FROM events
        GROUP BY 1
        HAVING MIN(CAST({ev_cols['ts']} AS TIMESTAMP)) < TIMESTAMP '{year}-08-01'
    ),
    ws_ret AS (
        SELECT w.{ws_cols['id']} AS ws_id,
               w.{ws_cols['plan']} AS plan,
               w.{ws_cols['country']} AS country,
               CASE WHEN CAST(w.{ws_cols['signup_at']} AS TIMESTAMP) < TIMESTAMP '{q3_s}' THEN 'Q2' ELSE 'Q3' END AS qtr,
               CAST(w.{ws_cols['signup_at']} AS TIMESTAMP) AS su_ts,
               MAX(CASE WHEN CAST(e.{ev_cols['ts']} AS TIMESTAMP) BETWEEN CAST(w.{ws_cols['signup_at']} AS TIMESTAMP) + INTERVAL 25 DAY
                                                                        AND CAST(w.{ws_cols['signup_at']} AS TIMESTAMP) + INTERVAL 35 DAY
                        THEN 1 ELSE 0 END) AS any_d30,
               MAX(CASE WHEN pa.ev_name IS NOT NULL
                         AND CAST(e.{ev_cols['ts']} AS TIMESTAMP) BETWEEN CAST(w.{ws_cols['signup_at']} AS TIMESTAMP) + INTERVAL 25 DAY
                                                                        AND CAST(w.{ws_cols['signup_at']} AS TIMESTAMP) + INTERVAL 35 DAY
                        THEN 1 ELSE 0 END) AS core_d30
        FROM workspaces w
        LEFT JOIN events e ON e.{ev_cols['ws']} = w.{ws_cols['id']}
        LEFT JOIN pre_aug_events pa ON pa.ev_name = e.{ev_cols['name']}
        WHERE CAST(w.{ws_cols['signup_at']} AS TIMESTAMP) >= TIMESTAMP '{q2_s}'
          AND CAST(w.{ws_cols['signup_at']} AS TIMESTAMP) < TIMESTAMP '{q3_e}'
        GROUP BY 1, 2, 3, 4, 5
    ),
    max_ev AS (SELECT MAX(CAST({ev_cols['ts']} AS TIMESTAMP)) AS max_ts FROM events)
    SELECT r.qtr,
           COUNT(*) AS n_all,
           AVG(r.any_d30) AS any_rate_all,
           AVG(CASE WHEN r.su_ts + INTERVAL 35 DAY <= m.max_ts THEN r.any_d30 END) AS any_rate_complete,
           AVG(CASE WHEN r.su_ts + INTERVAL 35 DAY <= m.max_ts THEN r.core_d30 END) AS core_rate_complete
    FROM ws_ret r CROSS JOIN max_ev m
    GROUP BY 1
    """
    ret_rows = {row[0]: row for row in con.execute(ret_sql).fetchall()}
    q2_r = ret_rows.get("Q2", ("Q2", 0, 0.0, 0.0, 0.0))
    q3_r = ret_rows.get("Q3", ("Q3", 0, 0.0, 0.0, 0.0))

    # Mix-standardization (Kitagawa) across plan for complete cohorts.
    mix_sql = f"""
    WITH pre_aug_events AS (
        SELECT {ev_cols['name']} AS ev_name FROM events GROUP BY 1
        HAVING MIN(CAST({ev_cols['ts']} AS TIMESTAMP)) < TIMESTAMP '{year}-08-01'
    ),
    max_ev AS (SELECT MAX(CAST({ev_cols['ts']} AS TIMESTAMP)) AS max_ts FROM events),
    ws_ret AS (
        SELECT w.{ws_cols['id']} AS ws_id,
               COALESCE(CAST(w.{ws_cols['plan']} AS VARCHAR), 'unknown') AS seg,
               CASE WHEN CAST(w.{ws_cols['signup_at']} AS TIMESTAMP) < TIMESTAMP '{q3_s}' THEN 'Q2' ELSE 'Q3' END AS qtr,
               MAX(CASE WHEN pa.ev_name IS NOT NULL
                         AND CAST(e.{ev_cols['ts']} AS TIMESTAMP) BETWEEN CAST(w.{ws_cols['signup_at']} AS TIMESTAMP) + INTERVAL 25 DAY
                                                                        AND CAST(w.{ws_cols['signup_at']} AS TIMESTAMP) + INTERVAL 35 DAY
                        THEN 1 ELSE 0 END) AS core_d30
        FROM workspaces w
        CROSS JOIN max_ev m
        LEFT JOIN events e ON e.{ev_cols['ws']} = w.{ws_cols['id']}
        LEFT JOIN pre_aug_events pa ON pa.ev_name = e.{ev_cols['name']}
        WHERE CAST(w.{ws_cols['signup_at']} AS TIMESTAMP) >= TIMESTAMP '{q2_s}'
          AND CAST(w.{ws_cols['signup_at']} AS TIMESTAMP) < TIMESTAMP '{q3_e}'
          AND CAST(w.{ws_cols['signup_at']} AS TIMESTAMP) + INTERVAL 35 DAY <= m.max_ts
        GROUP BY 1, 2, 3
    )
    SELECT qtr, seg, COUNT(*) AS n, AVG(core_d30) AS rate
    FROM ws_ret
    GROUP BY 1, 2
    """
    mix_rows = con.execute(mix_sql).fetchall()
    totals_q = {"Q2": sum(r[2] for r in mix_rows if r[0] == "Q2"), "Q3": sum(r[2] for r in mix_rows if r[0] == "Q3")}
    r0 = {r[1]: float(r[3] or 0.0) for r in mix_rows if r[0] == "Q2"}
    s0 = {r[1]: float(r[2] / totals_q["Q2"]) for r in mix_rows if r[0] == "Q2" and totals_q["Q2"] > 0}
    r1 = {r[1]: float(r[3] or 0.0) for r in mix_rows if r[0] == "Q3"}
    s1 = {r[1]: float(r[2] / totals_q["Q3"]) for r in mix_rows if r[0] == "Q3" and totals_q["Q3"] > 0}
    kit_mix, kit_within = kitagawa(r0, s0, r1, s1)

    retention_variants = [
        {"variant": "Any event (all cohorts, uncensored)", "q2_value": float(q2_r[2] or 0.0), "q3_value": float(q3_r[2] or 0.0), "note": "Includes September cohorts with incomplete 30d window and post-Aug events."},
        {"variant": "Any event (complete >=35d cohorts only)", "q2_value": float(q2_r[3] or 0.0), "q3_value": float(q3_r[3] or 0.0), "note": "Removes right-censoring bias."},
        {"variant": "Core pre-Aug events (complete cohorts)", "q2_value": float(q2_r[4] or 0.0), "q3_value": float(q3_r[4] or 0.0), "note": "Removes onboarding instrumentation inflation."},
    ]

    return {
        "year": year,
        "revenue_definitions": rev_defs,
        "signups": {
            "raw_q2": su_q2,
            "raw_q3": su_q3,
            "raw_pct_change": _pct_change(su_q2, su_q3),
            "dedup_q2": su_dedup_q2,
            "dedup_q3": su_dedup_q3,
            "dedup_pct_change": _pct_change(su_dedup_q2, su_dedup_q3),
        },
        "retention_variants": retention_variants,
        "kitagawa_plan": {"mix_effect": kit_mix, "within_effect": kit_within},
    }
