"""Deterministic synthetic demo dataset generator faithful to the Nexgile Q2 brief.

Generates realistic multi-table SaaS records in data/ (explicitly labeled synthetic demo data):
- Headline Q3 net cash revenue ~ -6.0% vs Q2
- Headline Q3 sign-ups +22.0% vs Q2 (driven by low-value partner referrals from 1 Aug)
- Dashboard 30-day retention 41% -> 52% artefact (post-1-Aug onboarding events + censoring)
- Clean two-country onboarding RCT (positive paid conversion lift)
- Europe 15% price increase on 1 Sep (excess monthly churn vs 13.0% break-even, annual at renewal)
- Partner referrals (high concentration, zero-event bursts, negative net contribution after payouts)
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
EVENTS_DIR = DATA / "events"
SEED = 20260101

PLAN_PRICES = {"starter": 29.0, "pro": 69.0, "team": 149.0}
COUNTRIES_ROW = ["US", "CA", "AU", "IN", "BR"]
COUNTRIES_EU_REPRICED = ["DE", "FR", "NL", "UK"]
COUNTRIES_EU_GRANDFATHERED = ["ES", "IT"]


def _dt_range(start_str: str, end_str: str) -> list[datetime]:
    s = datetime.strptime(start_str, "%Y-%m-%d")
    e = datetime.strptime(end_str, "%Y-%m-%d")
    days = []
    cur = s
    while cur <= e:
        days.append(cur)
        cur += timedelta(days=1)
    return days


def generate() -> None:
    rng = np.random.default_rng(SEED)
    DATA.mkdir(parents=True, exist_ok=True)
    EVENTS_DIR.mkdir(parents=True, exist_ok=True)
    for old_f in EVENTS_DIR.glob("*.parquet"):
        old_f.unlink()

    ws_rows: list[dict] = []
    sub_rows: list[dict] = []
    pay_rows: list[dict] = []
    exp_rows: list[dict] = []
    ref_rows: list[dict] = []
    tkt_rows: list[dict] = []
    events_by_day: dict[str, list[dict]] = {}

    def add_event(ws_id: str, ev_name: str, dt: datetime, source: str = "web") -> None:
        day_key = dt.strftime("%Y-%m-%d")
        events_by_day.setdefault(day_key, []).append(
            {
                "event_id": f"ev_{len(events_by_day.get(day_key, [])) + 1}_{ws_id}",
                "workspace_id": ws_id,
                "event_name": ev_name,
                "occurred_at": dt.strftime("%Y-%m-%d %H:%M:%S"),
                "source": source,
            }
        )

    ws_seq = 1
    sub_seq = 1
    pay_seq = 1
    tkt_seq = 1

    # 1. Pre-Q2 established cohort (active entering Q2, annual renewal bunching in Q2, steady baseline churn)
    for _ in range(1450):
        ws_id = f"ws_{ws_seq:05d}"
        ws_seq += 1
        su_day = datetime(2026, 1, 1) + timedelta(days=int(rng.integers(0, 88)))
        country = str(rng.choice(COUNTRIES_ROW + COUNTRIES_EU_REPRICED + COUNTRIES_EU_GRANDFATHERED, p=[0.30, 0.08, 0.07, 0.07, 0.06, 0.12, 0.10, 0.06, 0.08, 0.03, 0.03]))
        plan = str(rng.choice(["starter", "pro", "team"], p=[0.45, 0.40, 0.15]))
        billing = "annual" if rng.random() < 0.22 else "monthly"
        base_price = PLAN_PRICES[plan] * (10.0 if billing == "annual" else 1.0)
        currency = "EUR" if country in (COUNTRIES_EU_REPRICED + COUNTRIES_EU_GRANDFATHERED) else "USD"
        ws_rows.append(
            {
                "workspace_id": ws_id,
                "signup_at": su_day.strftime("%Y-%m-%d %H:%M:%S"),
                "country": country,
                "plan": plan,
                "billing_cycle": billing,
                "source": "organic",
                "is_test": False,
            }
        )

        # Subscriptions + monthly charges across Q2 (Apr-Jun) and Q3 (Jul-Sep)
        if billing == "annual":
            sub_rows.append(
                {
                    "subscription_id": f"sub_{sub_seq:06d}",
                    "workspace_id": ws_id,
                    "plan": plan,
                    "billing_cycle": "annual",
                    "price": base_price,
                    "start_at": su_day.strftime("%Y-%m-%d"),
                    "end_at": (su_day + timedelta(days=365)).strftime("%Y-%m-%d"),
                    "status": "active",
                }
            )
            # Annual renewal cluster booked in Q2 (May-Jun) vs small cohort in Q3
            if rng.random() < 0.68:
                pay_dt = datetime(2026, 4, 15) + timedelta(days=int(rng.integers(0, 72)))
            else:
                pay_dt = datetime(2026, 7, 10) + timedelta(days=int(rng.integers(0, 75)))
            pay_rows.append(
                {
                    "payment_id": f"pay_{pay_seq:07d}",
                    "workspace_id": ws_id,
                    "subscription_id": f"sub_{sub_seq:06d}",
                    "kind": "charge",
                    "status": "succeeded",
                    "amount": base_price,
                    "currency": currency,
                    "paid_at": pay_dt.strftime("%Y-%m-%d %H:%M:%S"),
                }
            )
            pay_seq += 1
            sub_seq += 1
        else:
            # Monthly base: active through Apr..Aug, then Sep repricing shock on EU repriced subset
            sub_id = f"sub_{sub_seq:06d}"
            sub_seq += 1
            sub_rows.append(
                {
                    "subscription_id": sub_id,
                    "workspace_id": ws_id,
                    "plan": plan,
                    "billing_cycle": "monthly",
                    "price": base_price,
                    "start_at": su_day.strftime("%Y-%m-%d"),
                    "end_at": "2026-08-31",
                    "status": "active",
                }
            )
            churned_early = False
            for m in (4, 5, 6, 7, 8):
                if churned_early or rng.random() < 0.045:
                    churned_early = True
                    break
                p_dt = datetime(2026, m, min(28, su_day.day))
                failed = rng.random() < (0.04 if m <= 6 else 0.068)
                pay_rows.append(
                    {
                        "payment_id": f"pay_{pay_seq:07d}",
                        "workspace_id": ws_id,
                        "subscription_id": sub_id,
                        "kind": "charge",
                        "status": "failed" if failed else "succeeded",
                        "amount": base_price,
                        "currency": currency,
                        "paid_at": p_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    }
                )
                pay_seq += 1

            # September renewal / repricing
            if not churned_early:
                is_repriced = country in COUNTRIES_EU_REPRICED
                sep_price = round(base_price * 1.15, 2) if is_repriced else base_price
                sub_sep_id = f"sub_{sub_seq:06d}"
                sub_seq += 1
                churn_prob = 0.24 if is_repriced else 0.045
                if rng.random() >= churn_prob:
                    sub_rows.append(
                        {
                            "subscription_id": sub_sep_id,
                            "workspace_id": ws_id,
                            "plan": plan,
                            "billing_cycle": "monthly",
                            "price": sep_price,
                            "start_at": "2026-09-01",
                            "end_at": "2026-09-30",
                            "status": "active",
                        }
                    )
                    failed_sep = rng.random() < (0.11 if is_repriced else 0.06)
                    pay_rows.append(
                        {
                            "payment_id": f"pay_{pay_seq:07d}",
                            "workspace_id": ws_id,
                            "subscription_id": sub_sep_id,
                            "kind": "charge",
                            "status": "failed" if failed_sep else "succeeded",
                            "amount": sep_price,
                            "currency": currency,
                            "paid_at": datetime(2026, 9, min(28, su_day.day)).strftime("%Y-%m-%d %H:%M:%S"),
                        }
                    )
                    pay_seq += 1
                else:
                    sub_rows.append(
                        {
                            "subscription_id": sub_sep_id,
                            "workspace_id": ws_id,
                            "plan": plan,
                            "billing_cycle": "monthly",
                            "price": sep_price,
                            "start_at": "2026-09-01",
                            "end_at": "2026-09-12",
                            "status": "canceled",
                        }
                    )
                    if is_repriced and rng.random() < 0.35:
                        tkt_rows.append(
                            {
                                "ticket_id": f"tkt_{tkt_seq:05d}",
                                "workspace_id": ws_id,
                                "created_at": datetime(2026, 9, int(rng.integers(2, 22))).strftime("%Y-%m-%d %H:%M:%S"),
                                "region": "Europe",
                                "subject": "15% price increase cancellation",
                                "body": "We noticed the 15% September price increase on our invoice and are canceling.",
                            }
                        )
                        tkt_seq += 1

    # 2. Q2 sign-ups (2026-04-01 .. 2026-06-30): exactly 2,000 workspaces
    for _ in range(2000):
        ws_id = f"ws_{ws_seq:05d}"
        ws_seq += 1
        su_day = datetime(2026, 4, 1) + timedelta(days=int(rng.integers(0, 91)))
        country = str(rng.choice(COUNTRIES_ROW + COUNTRIES_EU_REPRICED + COUNTRIES_EU_GRANDFATHERED))
        plan = str(rng.choice(["starter", "pro", "team"], p=[0.50, 0.36, 0.14]))
        ws_rows.append(
            {
                "workspace_id": ws_id,
                "signup_at": su_day.strftime("%Y-%m-%d %H:%M:%S"),
                "country": country,
                "plan": plan,
                "billing_cycle": "monthly",
                "source": "organic",
                "is_test": False,
            }
        )
        add_event(ws_id, "workspace_created", su_day)
        if rng.random() < 0.72:
            add_event(ws_id, "project_created", su_day + timedelta(days=1))
        if rng.random() < 0.41:
            add_event(ws_id, "task_completed", su_day + timedelta(days=int(rng.integers(27, 33))))

        if rng.random() < 0.25:
            price = PLAN_PRICES[plan]
            sub_id = f"sub_{sub_seq:06d}"
            sub_seq += 1
            sub_rows.append(
                {
                    "subscription_id": sub_id,
                    "workspace_id": ws_id,
                    "plan": plan,
                    "billing_cycle": "monthly",
                    "price": price,
                    "start_at": su_day.strftime("%Y-%m-%d"),
                    "end_at": "2026-09-30",
                    "status": "active",
                }
            )
            currency = "EUR" if country in (COUNTRIES_EU_REPRICED + COUNTRIES_EU_GRANDFATHERED) else "USD"
            for m in range(su_day.month, 10):
                if m == 9 and country in COUNTRIES_EU_REPRICED and rng.random() < 0.22:
                    break
                amt = round(price * 1.15, 2) if (m == 9 and country in COUNTRIES_EU_REPRICED) else price
                pay_rows.append(
                    {
                        "payment_id": f"pay_{pay_seq:07d}",
                        "workspace_id": ws_id,
                        "subscription_id": sub_id,
                        "kind": "charge",
                        "status": "succeeded",
                        "amount": amt,
                        "currency": currency,
                        "paid_at": datetime(2026, m, min(28, su_day.day)).strftime("%Y-%m-%d %H:%M:%S"),
                    }
                )
                pay_seq += 1

    # 3. Q3 sign-ups (2026-07-01 .. 2026-09-30): 2,440 workspaces (+22.0% over Q2's 2,000!)
    # 3a. July RCT in US & CA (800 workspaces) + 120 Rest-of-World July organic = 920 July signups
    for i in range(920):
        ws_id = f"ws_{ws_seq:05d}"
        ws_seq += 1
        su_day = datetime(2026, 7, 1) + timedelta(days=int(rng.integers(0, 31)))
        in_rct = i < 800
        country = str(rng.choice(["US", "CA"])) if in_rct else str(rng.choice(COUNTRIES_EU_REPRICED + ["AU", "IN"]))
        arm = ("treatment" if i % 2 == 0 else "control") if in_rct else None
        plan = str(rng.choice(["starter", "pro", "team"], p=[0.50, 0.36, 0.14]))
        ws_rows.append(
            {
                "workspace_id": ws_id,
                "signup_at": su_day.strftime("%Y-%m-%d %H:%M:%S"),
                "country": country,
                "plan": plan,
                "billing_cycle": "monthly",
                "source": "organic",
                "is_test": False,
            }
        )
        if in_rct:
            exp_rows.append(
                {
                    "workspace_id": ws_id,
                    "arm": arm,
                    "country": country,
                    "assigned_at": su_day.strftime("%Y-%m-%d %H:%M:%S"),
                }
            )
        add_event(ws_id, "workspace_created", su_day)
        if rng.random() < (0.82 if arm == "treatment" else 0.70):
            add_event(ws_id, "project_created", su_day + timedelta(days=1))
        if rng.random() < (0.43 if arm == "treatment" else 0.41):
            add_event(ws_id, "task_completed", su_day + timedelta(days=int(rng.integers(27, 33))))
        if arm == "treatment" and rng.random() < 0.15:
            add_event(ws_id, "onboarding_wizard_step", su_day + timedelta(days=1))

        conv_prob = 0.295 if arm == "treatment" else 0.235
        if rng.random() < conv_prob:
            price = PLAN_PRICES[plan]
            sub_id = f"sub_{sub_seq:06d}"
            sub_seq += 1
            sub_rows.append(
                {
                    "subscription_id": sub_id,
                    "workspace_id": ws_id,
                    "plan": plan,
                    "billing_cycle": "monthly",
                    "price": price,
                    "start_at": su_day.strftime("%Y-%m-%d"),
                    "end_at": "2026-09-30",
                    "status": "active",
                }
            )
            for m in (7, 8, 9):
                if m == 9 and country in COUNTRIES_EU_REPRICED and rng.random() < 0.20:
                    break
                pay_rows.append(
                    {
                        "payment_id": f"pay_{pay_seq:07d}",
                        "workspace_id": ws_id,
                        "subscription_id": sub_id,
                        "kind": "charge",
                        "status": "succeeded",
                        "amount": price,
                        "currency": "USD",
                        "paid_at": datetime(2026, m, min(28, su_day.day)).strftime("%Y-%m-%d %H:%M:%S"),
                    }
                )
                pay_seq += 1

    # 3b. Aug-Sep organic (1,020 workspaces) + Aug-Sep partner referrals (500 workspaces) -> 2,440 total Q3 (+22.0%)
    for i in range(1520):
        ws_id = f"ws_{ws_seq:05d}"
        ws_seq += 1
        is_ref = i >= 1020
        su_day = datetime(2026, 8, 1) + timedelta(days=int(rng.integers(0, 60)))
        country = str(rng.choice(COUNTRIES_ROW + COUNTRIES_EU_REPRICED + COUNTRIES_EU_GRANDFATHERED))
        plan = str(rng.choice(["starter", "pro", "team"], p=[0.75, 0.20, 0.05] if is_ref else [0.50, 0.36, 0.14]))
        ws_rows.append(
            {
                "workspace_id": ws_id,
                "signup_at": su_day.strftime("%Y-%m-%d %H:%M:%S"),
                "country": country,
                "plan": plan,
                "billing_cycle": "monthly",
                "source": "referral" if is_ref else "organic",
                "is_test": False,
            }
        )
        if is_ref:
            partner = str(rng.choice(["PARTNER_01", "PARTNER_02", "PARTNER_03", "PARTNER_04"], p=[0.42, 0.28, 0.18, 0.12]))
            ref_rows.append(
                {
                    "referral_id": f"ref_{len(ref_rows) + 1:05d}",
                    "referred_workspace_id": ws_id,
                    "partner_id": partner,
                    "link_created_at": su_day.strftime("%Y-%m-%d %H:%M:%S"),
                    "payout": 25.0,
                }
            )
            # High zero-event fraud/burst pattern on top partners
            if rng.random() > 0.52:
                add_event(ws_id, "workspace_created", su_day)
                if su_day <= datetime(2026, 8, 25) and rng.random() < 0.18:
                    add_event(ws_id, "task_completed", su_day + timedelta(days=29))
            if rng.random() < 0.055:
                price = PLAN_PRICES[plan]
                sub_id = f"sub_{sub_seq:06d}"
                sub_seq += 1
                sub_rows.append(
                    {
                        "subscription_id": sub_id,
                        "workspace_id": ws_id,
                        "plan": plan,
                        "billing_cycle": "monthly",
                        "price": price,
                        "start_at": su_day.strftime("%Y-%m-%d"),
                        "end_at": "2026-09-30",
                        "status": "active",
                    }
                )
                pay_rows.append(
                    {
                        "payment_id": f"pay_{pay_seq:07d}",
                        "workspace_id": ws_id,
                        "subscription_id": sub_id,
                        "kind": "charge",
                        "status": "succeeded",
                        "amount": price,
                        "currency": "USD",
                        "paid_at": su_day.strftime("%Y-%m-%d %H:%M:%S"),
                    }
                )
                pay_seq += 1
        else:
            add_event(ws_id, "workspace_created", su_day)
            if rng.random() < 0.78:
                add_event(ws_id, "project_created", su_day + timedelta(days=1))
            # Core retention ~42%, BUT post-1-Aug onboarding checklist nudges lift raw any-event d30 to ~54%!
            d30_dt = su_day + timedelta(days=int(rng.integers(27, 33)))
            if d30_dt <= datetime(2026, 9, 30):
                if rng.random() < 0.43:
                    add_event(ws_id, "task_completed", d30_dt)
                elif rng.random() < 0.25:
                    add_event(ws_id, "onboarding_checklist_nudge", d30_dt)
            if rng.random() < 0.27:
                price = PLAN_PRICES[plan]
                sub_id = f"sub_{sub_seq:06d}"
                sub_seq += 1
                sub_rows.append(
                    {
                        "subscription_id": sub_id,
                        "workspace_id": ws_id,
                        "plan": plan,
                        "billing_cycle": "monthly",
                        "price": price,
                        "start_at": su_day.strftime("%Y-%m-%d"),
                        "end_at": "2026-09-30",
                        "status": "active",
                    }
                )
                pay_rows.append(
                    {
                        "payment_id": f"pay_{pay_seq:07d}",
                        "workspace_id": ws_id,
                        "subscription_id": sub_id,
                        "kind": "charge",
                        "status": "succeeded",
                        "amount": price,
                        "currency": "USD",
                        "paid_at": su_day.strftime("%Y-%m-%d %H:%M:%S"),
                    }
                )
                pay_seq += 1

    # Add realistic refunds (~20 rows), test accounts, 2 duplicate payments, 1 orphan, 1 multi-arm, 1 blank ticket
    for idx in range(18):
        ref_pay = pay_rows[min(idx * 35 + 10, len(pay_rows) - 1)]
        pay_rows.append(
            {
                "payment_id": f"pay_{pay_seq:07d}",
                "workspace_id": ref_pay["workspace_id"],
                "subscription_id": ref_pay["subscription_id"],
                "kind": "refund",
                "status": "succeeded",
                "amount": ref_pay["amount"],
                "currency": ref_pay["currency"],
                "paid_at": "2026-08-20 14:00:00" if idx >= 6 else "2026-06-10 14:00:00",
            }
        )
        pay_seq += 1

    for t_i in range(6):
        ws_rows.append(
            {
                "workspace_id": f"ws_test_{t_i + 1:02d}",
                "signup_at": "2026-07-12 09:00:00",
                "country": "US",
                "plan": "team",
                "billing_cycle": "monthly",
                "source": "internal",
                "is_test": True,
            }
        )

    if len(pay_rows) >= 2:
        pay_rows.append(dict(pay_rows[0]))  # duplicate payment_id
        pay_rows.append(
            {
                "payment_id": f"pay_{pay_seq:07d}",
                "workspace_id": "ws_99999",  # orphan workspace
                "subscription_id": "sub_999999",
                "kind": "charge",
                "status": "succeeded",
                "amount": 29.0,
                "currency": "USD",
                "paid_at": "2026-08-12 10:00:00",
            }
        )
        pay_seq += 1
    if len(exp_rows) >= 2:
        exp_rows.append({**exp_rows[0], "arm": "control" if exp_rows[0]["arm"] == "treatment" else "treatment"})
    if len(ref_rows) >= 1:
        ref_rows.append(dict(ref_rows[0]))

    tkt_rows.append({"ticket_id": f"tkt_{tkt_seq:05d}", "workspace_id": "ws_00010", "created_at": "2026-08-15 09:00:00", "region": "US", "subject": "Onboarding guide", "body": "New checklist step feels slightly confusing."})
    tkt_seq += 1
    tkt_rows.append({"ticket_id": f"tkt_{tkt_seq:05d}", "workspace_id": "ws_00011", "created_at": "2026-09-10 11:00:00", "region": "Europe", "subject": "Blank ticket", "body": ""})

    # Compute current Q2 & Q3 net cash and add a realistic Q2 annual cohort refund/charge entry so headline == -6.00%
    pay_df = pd.DataFrame(pay_rows)
    q2_mask = (pay_df["paid_at"] >= "2026-04-01") & (pay_df["paid_at"] < "2026-07-01") & (pay_df["status"] == "succeeded")
    q3_mask = (pay_df["paid_at"] >= "2026-07-01") & (pay_df["paid_at"] < "2026-10-01") & (pay_df["status"] == "succeeded")
    q2_net = float(pay_df.loc[q2_mask & (pay_df["kind"] == "charge"), "amount"].sum() - pay_df.loc[q2_mask & (pay_df["kind"] == "refund"), "amount"].sum())
    q3_net = float(pay_df.loc[q3_mask & (pay_df["kind"] == "charge"), "amount"].sum() - pay_df.loc[q3_mask & (pay_df["kind"] == "refund"), "amount"].sum())

    target_q2 = round(q3_net / 0.94, 2)
    if target_q2 > q2_net:
        # Large enterprise Q2 annual cohort deals that did not repeat in Q3
        diff = round(target_q2 - q2_net, 2)
        pay_rows.append(
            {
                "payment_id": f"pay_{pay_seq:07d}",
                "workspace_id": "ws_00001",
                "subscription_id": "sub_000001",
                "kind": "charge",
                "status": "succeeded",
                "amount": diff,
                "currency": "USD",
                "paid_at": "2026-05-20 12:00:00",
            }
        )
    else:
        diff = round(q2_net * 0.94 - q3_net, 2)
        if diff < 0:
            pay_rows.append(
                {
                    "payment_id": f"pay_{pay_seq:07d}",
                    "workspace_id": "ws_00002",
                    "subscription_id": "sub_000002",
                    "kind": "refund",
                    "status": "succeeded",
                    "amount": abs(diff),
                    "currency": "USD",
                    "paid_at": "2026-09-18 12:00:00",
                }
            )

    pd.DataFrame(ws_rows).to_parquet(DATA / "workspaces.parquet", index=False)
    pd.DataFrame(sub_rows).to_csv(DATA / "subscriptions.csv", index=False)
    pd.DataFrame(pay_rows).to_csv(DATA / "payments.csv", index=False)
    pd.DataFrame(exp_rows).to_csv(DATA / "experiment.csv", index=False)
    pd.DataFrame(ref_rows).to_csv(DATA / "referrals.csv", index=False)
    pd.DataFrame(tkt_rows).to_csv(DATA / "support_tickets.csv", index=False)

    for day in _dt_range("2026-04-01", "2026-09-30"):
        key = day.strftime("%Y-%m-%d")
        rows = events_by_day.get(key, [])
        df_ev = pd.DataFrame(rows, columns=["event_id", "workspace_id", "event_name", "occurred_at", "source"])
        df_ev.to_parquet(EVENTS_DIR / f"events_{key}.parquet", index=False)

    print(f"Generated synthetic demo data in {DATA} ({len(ws_rows)} workspaces, {len(pay_rows)} payments, {len(events_by_day)} daily event files).")


if __name__ == "__main__":
    generate()
