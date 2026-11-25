"""Europe 15% price increase analysis via subscription repricing discovery and DiD."""

from __future__ import annotations

from typing import Any

from . import config as C
from .schema_helper import resolve_columns
from .stats_utils import confidence_label, did_boot


def run(con: Any, results: dict[str, Any]) -> dict[str, Any]:
    """Identify empirically repriced subscriptions and estimate September DiD vs rest-of-world."""
    year = results["year"]
    price_dt = C.launch_dates(year)["europe_price_rise"]
    q2_s, q3_s = C.quarter_bounds(year, 2)[0], C.quarter_bounds(year, 3)[0]
    q3_e = C.quarter_bounds(year, 3)[1]

    sub_cols = resolve_columns(
        con,
        "subscriptions",
        {
            "ws": ("workspace_id",),
            "price": ("price", "unit_price", "mrr", "amount"),
            "start": ("start_at", "start_date", "started_at", "current_period_start"),
        },
        {"plan": ("plan", "plan_tier"), "billing": ("billing_cycle", "interval", "cadence")},
    )
    pay_cols = resolve_columns(
        con,
        "payments",
        {"ws": ("workspace_id",), "amount": ("amount", "amount_cents", "total_amount"), "status": ("status",), "paid_at": ("paid_at", "created_at", "payment_date")},
        {"kind": ("kind", "type", "payment_type")},
    )
    ws_cols = resolve_columns(con, "workspaces", {"id": ("workspace_id", "id"), "signup_at": ("signup_at", "signup_date", "created_at")})

    amt, status, paid_at = pay_cols["amount"], pay_cols["status"], pay_cols["paid_at"]
    kind = pay_cols.get("kind")
    charge_cond = f"LOWER({kind}) IN ('charge','payment','invoice')" if kind else f"{amt} > 0"
    refund_cond = f"LOWER({kind}) IN ('refund','chargeback')" if kind else f"{amt} < 0"

    # Empirically detect workspaces experiencing ~15% subscription price jump on/after 1 September.
    df = con.execute(
        f"""
        WITH repriced_ws AS (
            SELECT DISTINCT {sub_cols['ws']} AS ws_id
            FROM (
                SELECT {sub_cols['ws']},
                       {sub_cols['price']} AS p_now,
                       LAG({sub_cols['price']}) OVER (PARTITION BY {sub_cols['ws']} ORDER BY CAST({sub_cols['start']} AS TIMESTAMP)) AS p_prev,
                       CAST({sub_cols['start']} AS TIMESTAMP) AS dt
                FROM subscriptions
            )
            WHERE dt >= TIMESTAMP '{price_dt}' AND p_prev > 0 AND p_now / p_prev >= 1.10
        ),
        cohort AS (
            SELECT w.{ws_cols['id']} AS ws_id,
                   CASE WHEN r.ws_id IS NOT NULL THEN 1 ELSE 0 END AS treated
            FROM workspaces w
            LEFT JOIN repriced_ws r ON r.ws_id = w.{ws_cols['id']}
            WHERE CAST(w.{ws_cols['signup_at']} AS TIMESTAMP) < TIMESTAMP '{price_dt}'
        ),
        ws_rev AS (
            SELECT {pay_cols['ws']} AS ws_id,
                   SUM(CASE WHEN CAST({paid_at} AS TIMESTAMP) >= TIMESTAMP '{year}-08-01' AND CAST({paid_at} AS TIMESTAMP) < TIMESTAMP '{price_dt}'
                             AND {charge_cond} AND LOWER({status})='succeeded' THEN ABS({amt})
                            WHEN CAST({paid_at} AS TIMESTAMP) >= TIMESTAMP '{year}-08-01' AND CAST({paid_at} AS TIMESTAMP) < TIMESTAMP '{price_dt}'
                             AND {refund_cond} AND LOWER({status})='succeeded' THEN -ABS({amt}) ELSE 0 END) AS aug_rev,
                   SUM(CASE WHEN CAST({paid_at} AS TIMESTAMP) >= TIMESTAMP '{price_dt}' AND CAST({paid_at} AS TIMESTAMP) < TIMESTAMP '{q3_e}'
                             AND {charge_cond} AND LOWER({status})='succeeded' THEN ABS({amt})
                            WHEN CAST({paid_at} AS TIMESTAMP) >= TIMESTAMP '{price_dt}' AND CAST({paid_at} AS TIMESTAMP) < TIMESTAMP '{q3_e}'
                             AND {refund_cond} AND LOWER({status})='succeeded' THEN -ABS({amt}) ELSE 0 END) AS sep_rev,
                   MAX(CASE WHEN CAST({paid_at} AS TIMESTAMP) >= TIMESTAMP '{price_dt}' AND CAST({paid_at} AS TIMESTAMP) < TIMESTAMP '{q3_e}'
                             AND {charge_cond} AND LOWER({status})='succeeded' THEN 1 ELSE 0 END) AS active_sep,
                   MAX(CASE WHEN CAST({paid_at} AS TIMESTAMP) >= TIMESTAMP '{year}-08-01' AND CAST({paid_at} AS TIMESTAMP) < TIMESTAMP '{price_dt}'
                             AND {charge_cond} AND LOWER({status})='succeeded' THEN 1 ELSE 0 END) AS active_aug
            FROM payments
            GROUP BY 1
        )
        SELECT c.ws_id, c.treated,
               COALESCE(r.aug_rev, 0.0) AS aug_rev,
               COALESCE(r.sep_rev, 0.0) AS sep_rev,
               COALESCE(r.active_aug, 0) AS active_aug,
               COALESCE(r.active_sep, 0) AS active_sep
        FROM cohort c
        LEFT JOIN ws_rev r ON r.ws_id = c.ws_id
        WHERE COALESCE(r.active_aug, 0) = 1
        """
    ).fetchdf()

    t_df = df[df["treated"] == 1]
    c_df = df[df["treated"] == 0]
    n_t = int(len(t_df))
    if n_t == 0 or len(c_df) == 0:
        did_est, did_lo, did_hi = 0.0, 0.0, 0.0
        vol_est, vol_lo, vol_hi = 0.0, 0.0, 0.0
    else:
        did_est, did_lo, did_hi = did_boot(t_df["aug_rev"], t_df["sep_rev"], c_df["aug_rev"], c_df["sep_rev"], offset=11)
        vol_est, vol_lo, vol_hi = did_boot(t_df["active_aug"], t_df["active_sep"], c_df["active_aug"], c_df["active_sep"], offset=12)

    q3_delta = did_est * n_t
    q3_lo = did_lo * n_t
    q3_hi = did_hi * n_t

    event_study_rows = con.execute(
        f"""
        WITH repriced_ws AS (
            SELECT DISTINCT {sub_cols['ws']} AS ws_id
            FROM (
                SELECT {sub_cols['ws']}, {sub_cols['price']} AS p_now,
                       LAG({sub_cols['price']}) OVER (PARTITION BY {sub_cols['ws']} ORDER BY CAST({sub_cols['start']} AS TIMESTAMP)) AS p_prev,
                       CAST({sub_cols['start']} AS TIMESTAMP) AS dt
                FROM subscriptions
            ) WHERE dt >= TIMESTAMP '{price_dt}' AND p_prev > 0 AND p_now / p_prev >= 1.10
        )
        SELECT DATE_TRUNC('week', CAST(p.{paid_at} AS TIMESTAMP))::DATE::VARCHAR AS week,
               CASE WHEN r.ws_id IS NOT NULL THEN 'Europe_repriced' ELSE 'Rest_of_world' END AS region,
               COUNT(DISTINCT p.{pay_cols['ws']}) AS paying_workspaces
        FROM payments p
        LEFT JOIN repriced_ws r ON r.ws_id = p.{pay_cols['ws']}
        WHERE CAST(p.{paid_at} AS TIMESTAMP) >= TIMESTAMP '{q2_s}'
          AND CAST(p.{paid_at} AS TIMESTAMP) < TIMESTAMP '{q3_e}'
          AND {charge_cond} AND LOWER({status})='succeeded'
        GROUP BY 1, 2
        ORDER BY 1, 2
        """
    ).fetchall()
    event_study = [
        {"week": str(w), "region": str(reg), "metric": "paying_workspaces", "value": float(val)}
        for w, reg, val in event_study_rows
    ]

    breakeven = C.BREAK_EVEN_VOLUME_LOSS
    verdict = "STOP" if (-vol_est > breakeven and q3_hi < 0) else ("KEEP" if q3_lo >= 0 else "CHANGE")
    return {
        "n_repriced": n_t,
        "event_study": event_study,
        "did": [
            {
                "metric": "September net revenue per active workspace (DiD)",
                "estimate": did_est,
                "ci_low": did_lo,
                "ci_high": did_hi,
                "plain_words": f"Relative to non-repriced workspaces, repriced workspaces shifted by {did_est:+.2f}/ws in Sep (95% CI {did_lo:+.2f} to {did_hi:+.2f}).",
            },
            {
                "metric": "September paying retention rate (DiD vs break-even -13.0%)",
                "estimate": vol_est,
                "ci_low": vol_lo,
                "ci_high": vol_hi,
                "plain_words": f"Paying share changed by {vol_est:+.2%} vs break-even loss limit of -{breakeven:.1%}.",
            },
        ],
        "decision": {
            "initiative": "price_europe",
            "verdict": verdict,
            "rule_applied": f"Break-even volume loss is 1 - 1/1.15 = {breakeven:.1%}; Stop if volume loss exceeds break-even across segments, Keep if net >= 0, else Change scope.",
            "reason": f"Estimated Q3 DiD effect {q3_delta:+.2f} across {n_t} repriced workspaces (~1 month post exposure).",
            "confidence": "Low" if n_t == 0 else confidence_label(q3_lo, q3_hi, "did"),
        },
        "bridge_bar": {
            "name": "Europe price",
            "delta": q3_delta,
            "lo": q3_lo,
            "hi": q3_hi,
            "design": "did",
            "method": "Difference-in-differences (Aug vs Sep, repriced vs non-repriced)",
            "evidence": f"Applied to {n_t} empirically repriced workspaces starting {price_dt}; ~1 month post window.",
        },
    }
