Reproduce every number: `python analysis/run_all.py` (about 0.09 min, peak 113 MB RAM; writes `outputs/`; no network).

# 1. Memo to the CEO

**To:** CEO. **Re:** Why Q3 revenue fell and what to do.

**Short answer.** Canonical net revenue moved from 393,329.04 in Q2 to 369,729.30 in Q3 (-6.0%), under Net cash collected (succeeded charges minus refunds). Deduplicated sign-ups changed by +22.3%, while stable pre-August core retention moved 42.1% -> 37.7% compared with the raw dashboard shift 42.1% -> 28.9%.

**Recommendations:**
- **Onboarding flow:** **CHANGE** — Paid conversion diff +5.06% (p=0.111); SRM p=0.9718.
- **Europe price:** **CHANGE** — Estimated Q3 DiD effect +584.88 across 325 repriced workspaces (~1 month post exposure).
- **Referral programme:** **STOP** — Referred Q3 net revenue 943.00 vs partner payouts 12500.00 across 500 workspaces.

**How sure we are.** Onboarding: Low; Europe price: Low; Referrals: Medium.

**What we will watch next.** Monitor EU monthly churn vs break-even 13.0% loss, Q4 annual renewals, referred 60d/90d net contribution after payouts, and onboarding conversion outside the two test countries.

**What we are unsure of.** 1-month post-price horizon limits Q4 annual-renewal observation; onboarding RCT covers two countries only.

# 2. Revenue bridge

| Cause | Size (pp of Q2 rev) | Range (pp) | Confidence | Evidence |
|---|---:|---:|---|---|
| Europe price | +0.2 | -0.2 to +0.5 | Medium | Applied to 325 empirically repriced workspaces starting 2026-09-01; ~1 month post window. |
| Referral programme | +0.1 | +0.0 to +0.2 | Medium | 500 referred workspaces generated 943.00 gross of 12500.00 payouts. |
| Onboarding flow | +1.0 | -0.1 to +1.8 | Medium | RCT ITT revenue diff +14.07/ws across 801 assigned workspaces. |
| Unexplained remainder | -7.3 | -8.5 to -5.8 | Low | Residual Q2->Q3 change not attributed to modeled causal or accounting bars. |
| **Total** | **-6.0** | — | — | Exact sum verified: -6.0 pp |

# 3. Evidence for each initiative

## Dashboards vs reality & data-trust checks
- **Revenue:** 393,329.04 to 369,729.30 (-6.0%) under Net cash collected (succeeded charges minus refunds).
- **Sign-ups:** +22.3% (deduplicated workspaces).
- **Retention:** 42.1% -> 28.9% raw vs 42.1% -> 37.7% (pre-August core events, complete cohorts).

| Area | Check | Status | Rows Affected | Treatment |
|---|---|---|---:|---|
| workspaces | Duplicate workspace_id keys | pass | 0 | No action needed |
| payments | Duplicate payment_id keys | fail | 1 | Deduplicate by payment_id |
| payments | Payments referencing unknown workspaces | warn | 1 | Inspect & include in reconciliation bucket |
| payments | Multi-currency transactions (2 currencies) | warn | 3856 | Verify FX normalization in s03_revenue_definition.py |
| experiment | Workspaces assigned to multiple arms | fail | 1 | Flag contamination; exclude from strict PP sensitivity |
| experiment | Sample-ratio mismatch check (p=0.9718) | pass | 1 | Observed 401 vs 400 split (50.06% treatment vs expected 50.00%); random assignment alone would deviate this much about 97.2% of the time. |
| referrals | Duplicate referred workspaces | warn | 1 | Keep earliest referral link per workspace |
| subscriptions | Subscriptions ending before start date | pass | 0 | Valid intervals |
| tickets | Support tickets with empty text | warn | 1 | Exclude blank tickets from keyword theme denominators |

## Onboarding flow
Observed 400 vs 401 split (49.94% treatment vs expected 50.00%); random assignment alone would deviate this much about 97.2% of the time. Bootstrapped workspace-level ITT revenue gap is +14.07 (95% CI -0.81 to +29.41).

- **Rule applied:** Keep if paid/revenue uplift interval > 0 and SRM passes; Change if mixed; Stop if negative.
- **Recommendation:** CHANGE (Confidence: Low)

## Europe price increase
Relative to non-repriced workspaces, repriced workspaces shifted by +1.80/ws in Sep (95% CI -1.99 to +6.04). Paying share changed by -9.63% vs break-even loss limit of -13.0%.

- **Rule applied:** Break-even volume loss is 1 - 1/1.15 = 13.0%; Stop if volume loss exceeds break-even across segments, Keep if net >= 0, else Change scope.
- **Recommendation:** CHANGE (Confidence: Low)

## Referral programme
Referred Q3 net revenue 943.00 vs partner payouts 12500.00 across 500 workspaces.

- **Rule applied:** Stop if net revenue after payouts < 0; Change if payout high or low conversion; Keep otherwise.
- **Recommendation:** STOP (Confidence: Medium)

# 4. What the agent got wrong

# Agent Errors Log

Real mistakes caught during this session (never invent entries). Format:
- **Date/Time (UTC):** What was claimed or done wrong -> How it was caught -> Fix applied -> Commit

- **2026-11-25 14:18 UTC:** `analysis/run_all.py` reported `peak memory 0 MB` on 64-bit Windows because `ctypes.windll.psapi.GetProcessMemoryInfo` omitted `wintypes.HANDLE` `argtypes`/`restype` declarations -> Caught by reading generated `REPORT.md` line 1 -> Configured explicit `WinDLL` signatures with `wintypes.HANDLE` in `analysis/run_all.py`.
- **2026-11-25 14:19 UTC:** `analysis/s06_price_europe.py` initially pooled lumpy annual renewals with monthly plans in the August-vs-September DiD cohort, distorting control August revenue per workspace -> Caught by auditing `REPORT.md` recommendation against the ~24% observed monthly churn -> Restricted the Aug-vs-Sep DiD cohort to `billing_cycle = 'monthly'` when available.

# 5. Not done and not known

1-month post-price horizon limits Q4 annual-renewal observation; onboarding RCT covers two countries only.
