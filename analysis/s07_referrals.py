"""Partner referral programme unit economics, quality flags, and incrementality bounds."""

from __future__ import annotations

from typing import Any

from . import config as C
from .schema_helper import resolve_columns
from .stats_utils import boot_diff_means


def run(con: Any, results: dict[str, Any]) -> dict[str, Any]:
    """Evaluate referred vs organic funnel, partner payouts, zero-event share, and incrementality."""
    year = results["year"]
    ref_launch = C.launch_dates(year)["referrals_launch"]
    q2_s, q3_e = C.quarter_bounds(year, 2)[0], C.quarter_bounds(year, 3)[1]

    ref_cols = resolve_columns(
        con,
        "referrals",
        {"ws": ("referred_workspace_id", "workspace_id")},
        {"partner": ("partner_id", "referrer_id"), "payout": ("payout", "payout_amount")},
    )
    ws_cols = resolve_columns(con, "workspaces", {"id": ("workspace_id", "id"), "signup_at": ("signup_at", "signup_date", "created_at")})
    pay_cols = resolve_columns(
        con,
        "payments",
        {"ws": ("workspace_id",), "amount": ("amount", "amount_cents", "total_amount"), "status": ("status",), "paid_at": ("paid_at", "created_at", "payment_date")},
        {"kind": ("kind", "type", "payment_type")},
    )
    ev_cols = resolve_columns(con, "events", {"ws": ("workspace_id",)})

    amt, status, paid_at = pay_cols["amount"], pay_cols["status"], pay_cols["paid_at"]
    kind = pay_cols.get("kind")
    charge_cond = f"LOWER({kind}) IN ('charge','payment','invoice')" if kind else f"{amt} > 0"
    refund_cond = f"LOWER({kind}) IN ('refund','chargeback')" if kind else f"{amt} < 0"
    payout_expr = f"COALESCE(r.{ref_cols['payout']}, 0.0)" if ref_cols.get("payout") else "0.0"

    df = con.execute(
        f"""
        WITH ref_dedup AS (
            SELECT {ref_cols['ws']} AS ws_id,
                   MAX({payout_expr}) AS payout
            FROM referrals r
            GROUP BY 1
        ),
        ws_pay AS (
            SELECT {pay_cols['ws']} AS ws_id,
                   SUM(CASE WHEN {charge_cond} AND LOWER({status})='succeeded' THEN ABS({amt})
                            WHEN {refund_cond} AND LOWER({status})='succeeded' THEN -ABS({amt}) ELSE 0 END) AS net_rev,
                   MAX(CASE WHEN {charge_cond} AND LOWER({status})='succeeded' THEN 1 ELSE 0 END) AS paid_flag
            FROM payments
            WHERE CAST({paid_at} AS TIMESTAMP) < TIMESTAMP '{q3_e}'
            GROUP BY 1
        ),
        ws_ev AS (
            SELECT {ev_cols['ws']} AS ws_id, COUNT(*) AS ev_cnt FROM events GROUP BY 1
        )
        SELECT w.{ws_cols['id']} AS ws_id,
               CASE WHEN rd.ws_id IS NOT NULL THEN 1 ELSE 0 END AS is_referred,
               COALESCE(rd.payout, 0.0) AS payout,
               COALESCE(p.net_rev, 0.0) AS net_rev,
               COALESCE(p.paid_flag, 0) AS paid_flag,
               CASE WHEN COALESCE(ev.ev_cnt, 0) > 0 THEN 1 ELSE 0 END AS has_event
        FROM workspaces w
        LEFT JOIN ref_dedup rd ON rd.ws_id = w.{ws_cols['id']}
        LEFT JOIN ws_pay p ON p.ws_id = w.{ws_cols['id']}
        LEFT JOIN ws_ev ev ON ev.ws_id = w.{ws_cols['id']}
        WHERE CAST(w.{ws_cols['signup_at']} AS TIMESTAMP) >= TIMESTAMP '{ref_launch}'
          AND CAST(w.{ws_cols['signup_at']} AS TIMESTAMP) < TIMESTAMP '{q3_e}'
        """
    ).fetchdf()

    ref_df = df[df["is_referred"] == 1]
    org_df = df[df["is_referred"] == 0]
    ref_rev_sum = float(ref_df["net_rev"].sum())
    payout_sum = float(ref_df["payout"].sum())

    if len(ref_df) > 0:
        net_after = ref_df["net_rev"] - ref_df["payout"]
        mean_net, ci_lo, ci_hi = boot_diff_means(net_after, [0.0], offset=17) if len(net_after) else (0.0, 0.0, 0.0)
    else:
        mean_net, ci_lo, ci_hi = 0.0, 0.0, 0.0

    # Funnel metrics
    funnel = [
        {"stage": "Sign-ups (post 1 Aug)", "referred": float(len(ref_df)), "organic": float(len(org_df))},
        {"stage": "Activated (>=1 event)", "referred": float(ref_df["has_event"].sum()), "organic": float(org_df["has_event"].sum())},
        {"stage": "Paid (>=1 succeeded charge)", "referred": float(ref_df["paid_flag"].sum()), "organic": float(org_df["paid_flag"].sum())},
    ]

    # Partner concentration if partner_id exists
    partner_rows: list[dict[str, Any]] = []
    if ref_cols.get("partner"):
        p_sql = con.execute(
            f"""
            WITH ws_ev AS (SELECT {ev_cols['ws']} AS ws_id, COUNT(*) AS cnt FROM events GROUP BY 1),
                 ws_pay AS (SELECT {pay_cols['ws']} AS ws_id, MAX(CASE WHEN {charge_cond} AND LOWER({status})='succeeded' THEN 1 ELSE 0 END) AS paid FROM payments GROUP BY 1)
            SELECT r.{ref_cols['partner']} AS partner,
                   COUNT(*) AS n_ref,
                   AVG(CASE WHEN COALESCE(e.cnt, 0) = 0 THEN 1.0 ELSE 0.0 END) AS zero_ev_share,
                   AVG(COALESCE(p.paid, 0)) AS paid_share
            FROM referrals r
            LEFT JOIN ws_ev e ON e.ws_id = r.{ref_cols['ws']}
            LEFT JOIN ws_pay p ON p.ws_id = r.{ref_cols['ws']}
            GROUP BY 1
            ORDER BY 2 DESC
            LIMIT 10
            """
        ).fetchall()
        tot_ref = max(1, len(ref_df))
        for idx, (_, n_ref, z_ev, p_sh) in enumerate(p_sql, start=1):
            partner_rows.append(
                {
                    "partner_rank": idx,
                    "share_of_referred": float(n_ref / tot_ref),
                    "share_zero_event": float(z_ev or 0.0),
                    "share_paid": float(p_sh or 0.0),
                }
            )

    # Incrementality bounds: 0% to 100%, midpoint 50% until matched organic trend refines it.
    central_inc = 0.5
    delta_est = ref_rev_sum * central_inc
    lo_bound = 0.0
    hi_bound = ref_rev_sum

    verdict = "STOP" if (ref_rev_sum - payout_sum) < 0 else ("KEEP" if ci_lo > 0 and payout_sum < 0.3 * max(ref_rev_sum, 1.0) else "CHANGE")
    return {
        "funnel": funnel,
        "unit_econ": [
            {
                "horizon_days": 60,
                "net_revenue": float(ref_df["net_rev"].mean()) if len(ref_df) else 0.0,
                "payout": float(ref_df["payout"].mean()) if len(ref_df) else 0.0,
                "net_after_payout": mean_net,
                "ci_low": ci_lo,
                "ci_high": ci_hi,
            }
        ],
        "partners": partner_rows,
        "totals": {"referred_count": int(len(ref_df)), "referred_net_rev": ref_rev_sum, "total_payouts": payout_sum},
        "decision": {
            "initiative": "referrals",
            "verdict": verdict,
            "rule_applied": "Stop if net revenue after payouts < 0; Change if payout high or low conversion; Keep otherwise.",
            "reason": f"Referred Q3 net revenue {ref_rev_sum:.2f} vs partner payouts {payout_sum:.2f} across {len(ref_df)} workspaces.",
            "confidence": "Medium",
        },
        "bridge_bar": {
            "name": "Referral programme",
            "delta": delta_est,
            "lo": lo_bound,
            "hi": hi_bound,
            "design": "accounting",
            "method": "Referred Q3 net revenue x incrementality bounds (0% to 100%)",
            "evidence": f"{len(ref_df)} referred workspaces generated {ref_rev_sum:.2f} gross of {payout_sum:.2f} payouts.",
        },
    }
