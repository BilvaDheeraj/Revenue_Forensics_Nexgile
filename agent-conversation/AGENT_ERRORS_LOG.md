# Agent Errors Log

Real mistakes caught during this session (never invent entries). Format:
- **Date/Time (UTC):** What was claimed or done wrong -> How it was caught -> Fix applied -> Commit

- **2026-11-25 14:18 UTC:** `analysis/run_all.py` reported `peak memory 0 MB` on 64-bit Windows because `ctypes.windll.psapi.GetProcessMemoryInfo` omitted `wintypes.HANDLE` `argtypes`/`restype` declarations -> Caught by reading generated `REPORT.md` line 1 -> Configured explicit `WinDLL` signatures with `wintypes.HANDLE` in `analysis/run_all.py`.
- **2026-11-25 14:19 UTC:** `analysis/s06_price_europe.py` initially pooled lumpy annual renewals with monthly plans in the August-vs-September DiD cohort, distorting control August revenue per workspace -> Caught by auditing `REPORT.md` recommendation against the ~24% observed monthly churn -> Restricted the Aug-vs-Sep DiD cohort to `billing_cycle = 'monthly'` when available.
