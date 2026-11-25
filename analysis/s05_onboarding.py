"""Onboarding randomized experiment analysis (SRM, covariate balance, ITT, extrapolation)."""

from __future__ import annotations

from typing import Any

from . import config as C
from .schema_helper import resolve_columns
from .stats_utils import boot_diff_means, confidence_label, smd, srm_check, two_prop_z


def run(con: Any, results: dict[str, Any]) -> dict[str, Any]:
    """Run ITT analysis on experiment.csv with SRM, balance, and extrapolation bounds."""
    year = results["year"]
    launch = C.launch_dates(year)["onboarding_global"]
    _, q3_e = C.quarter_bounds(year, 3)

    exp_cols = resolve_columns(
        con,
        "experiment",
        {"ws": ("workspace_id",), "arm": ("arm", "variant", "group", "treatment")},
        {"assigned_at": ("assigned_at", "assigned_date", "created_at")},
    )
    ws_cols = resolve_columns(
        con,
        "workspaces",
        {"id": ("workspace_id", "id"), "country": ("country", "country_code"), "plan": ("plan", "plan_tier"), "signup_at": ("signup_at", "signup_date", "created_at")},
    )
    pay_cols = resolve_columns(
        con,
        "payments",
        {"ws": ("workspace_id",), "amount": ("amount", "amount_cents", "total_amount"), "status": ("status",), "paid_at": ("paid_at", "created_at", "payment_date")},
        {"kind": ("kind", "type", "payment_type")},
    )

    amt, status, paid_at = pay_cols["amount"], pay_cols["status"], pay_cols["paid_at"]
    kind = pay_cols.get("kind")
    charge_cond = f"LOWER({kind}) IN ('charge','payment','invoice')" if kind else f"{amt} > 0"
    refund_cond = f"LOWER({kind}) IN ('refund','chargeback')" if kind else f"{amt} < 0"

    df = con.execute(
        f"""
        WITH ws_pay AS (
            SELECT {pay_cols['ws']} AS ws_id,
                   SUM(CASE WHEN {charge_cond} AND LOWER({status})='succeeded' THEN ABS({amt})
                            WHEN {refund_cond} AND LOWER({status})='succeeded' THEN -ABS({amt}) ELSE 0 END) AS net_rev,
                   MAX(CASE WHEN {charge_cond} AND LOWER({status})='succeeded' THEN 1 ELSE 0 END) AS paid_flag
            FROM payments
            WHERE CAST({paid_at} AS TIMESTAMP) < TIMESTAMP '{q3_e}'
            GROUP BY 1
        )
        SELECT e.{exp_cols['ws']} AS workspace_id,
               LOWER(CAST(e.{exp_cols['arm']} AS VARCHAR)) AS arm,
               w.{ws_cols['country']} AS country,
               w.{ws_cols['plan']} AS plan,
               COALESCE(p.net_rev, 0.0) AS net_rev,
               COALESCE(p.paid_flag, 0) AS paid_flag
        FROM experiment e
        JOIN workspaces w ON w.{ws_cols['id']} = e.{exp_cols['ws']}
        LEFT JOIN ws_pay p ON p.ws_id = e.{exp_cols['ws']}
        """
    ).fetchdf()

    arm_vals = sorted(df["arm"].unique().tolist())
    treat_label = next((a for a in arm_vals if any(k in a for k in ("treat", "new", "var", "b"))), arm_vals[-1])
    ctrl_label = next((a for a in arm_vals if a != treat_label), arm_vals[0])

    t_df = df[df["arm"] == treat_label]
    c_df = df[df["arm"] == ctrl_label]
    chi2, srm_p, srm_plain = srm_check(len(t_df), len(c_df), 0.5)

    rev_diff, rev_lo, rev_hi = boot_diff_means(t_df["net_rev"], c_df["net_rev"], offset=5)
    paid_diff, _, paid_p, paid_plain = two_prop_z(
        float(t_df["paid_flag"].sum()), len(t_df), float(c_df["paid_flag"].sum()), len(c_df)
    )
    _, paid_lo, paid_hi = boot_diff_means(t_df["paid_flag"], c_df["paid_flag"], offset=6)

    # Pre-treatment covariate balance by top country/plan indicator.
    balance_rows: list[dict[str, Any]] = []
    for cov_col in ("country", "plan"):
        top_val = df[cov_col].mode().iloc[0] if not df.empty else ""
        t_ind = (t_df[cov_col] == top_val).astype(float)
        c_ind = (c_df[cov_col] == top_val).astype(float)
        balance_rows.append(
            {
                "covariate": f"{cov_col}=={top_val}",
                "control": float(c_ind.mean()),
                "treatment": float(t_ind.mean()),
                "std_diff": smd(t_ind, c_ind),
            }
        )

    # Extrapolate to post-launch Q3 new workspaces (0.5x to 1.0x transportability range).
    post_new_rev = float(
        con.execute(
            f"""
            SELECT COALESCE(SUM(CASE WHEN {charge_cond} AND LOWER({status})='succeeded' THEN ABS({amt})
                                     WHEN {refund_cond} AND LOWER({status})='succeeded' THEN -ABS({amt}) ELSE 0 END), 0.0)
            FROM payments p
            JOIN workspaces w ON w.{ws_cols['id']} = p.{pay_cols['ws']}
            WHERE CAST(w.{ws_cols['signup_at']} AS TIMESTAMP) >= TIMESTAMP '{launch}'
              AND CAST(w.{ws_cols['signup_at']} AS TIMESTAMP) < TIMESTAMP '{q3_e}'
              AND CAST(p.{paid_at} AS TIMESTAMP) < TIMESTAMP '{q3_e}'
            """
        ).fetchone()[0]
    )
    ctrl_mean = float(c_df["net_rev"].mean()) if len(c_df) else 0.0
    rel_u = (rev_diff / ctrl_mean) if ctrl_mean > 0 else 0.0
    delta_est = post_new_rev * (rel_u / (1.0 + rel_u)) if (1.0 + rel_u) > 0 else 0.0
    rel_lo = (rev_lo / ctrl_mean) if ctrl_mean > 0 else 0.0
    rel_hi = (rev_hi / ctrl_mean) if ctrl_mean > 0 else 0.0
    raw_lo = post_new_rev * (rel_lo / (1.0 + rel_lo)) if (1.0 + rel_lo) > 0 else delta_est
    raw_hi = post_new_rev * (rel_hi / (1.0 + rel_hi)) if (1.0 + rel_hi) > 0 else delta_est
    lo_bound = min(raw_lo * 0.5, raw_lo, raw_hi * 0.5, raw_hi)
    hi_bound = max(raw_lo * 0.5, raw_lo, raw_hi * 0.5, raw_hi)

    verdict = "KEEP" if (paid_lo > 0 and rev_lo >= 0 and srm_p >= 0.001) else ("STOP" if rev_hi < 0 else "CHANGE")
    return {
        "srm": {"chi2": chi2, "p_value": srm_p, "plain": srm_plain},
        "balance": balance_rows,
        "summary": [
            {
                "metric": "Net revenue per assigned workspace",
                "control": float(c_df["net_rev"].mean()),
                "treatment": float(t_df["net_rev"].mean()),
                "diff": rev_diff,
                "ci_low": rev_lo,
                "ci_high": rev_hi,
                "n_control": int(len(c_df)),
                "n_treatment": int(len(t_df)),
                "srm_p": srm_p,
                "plain_words": f"Bootstrapped workspace-level ITT revenue gap is {rev_diff:+.2f} (95% CI {rev_lo:+.2f} to {rev_hi:+.2f}).",
            },
            {
                "metric": "Paid conversion rate",
                "control": float(c_df["paid_flag"].mean()),
                "treatment": float(t_df["paid_flag"].mean()),
                "diff": paid_diff,
                "ci_low": paid_lo,
                "ci_high": paid_hi,
                "n_control": int(len(c_df)),
                "n_treatment": int(len(t_df)),
                "srm_p": srm_p,
                "plain_words": paid_plain,
            },
        ],
        "decision": {
            "initiative": "onboarding",
            "verdict": verdict,
            "rule_applied": "Keep if paid/revenue uplift interval > 0 and SRM passes; Change if mixed; Stop if negative.",
            "reason": f"Paid conversion diff {paid_diff:+.2%} (p={paid_p:.3f}); SRM p={srm_p:.4f}.",
            "confidence": confidence_label(rev_lo, rev_hi, "rct"),
        },
        "bridge_bar": {
            "name": "Onboarding flow",
            "delta": delta_est,
            "lo": lo_bound,
            "hi": hi_bound,
            "design": "rct",
            "method": "RCT ITT scaled to post-1-Aug cohort (0.5x-1.0x transportability)",
            "evidence": f"RCT ITT revenue diff {rev_diff:+.2f}/ws across {len(df)} assigned workspaces.",
        },
    }
