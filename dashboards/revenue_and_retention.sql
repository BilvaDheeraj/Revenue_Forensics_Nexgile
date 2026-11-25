-- Legacy dashboard queries (synthetic companion to the Nexgile Q2 brief).
-- NOTE: Inspect carefully for definitions, censoring, and post-launch event drift!

-- Dashboard Revenue Query (Q2 vs Q3 Net Cash)
SELECT
  CASE
    WHEN paid_at >= '2026-04-01' AND paid_at < '2026-07-01' THEN 'Q2'
    WHEN paid_at >= '2026-07-01' AND paid_at < '2026-10-01' THEN 'Q3'
  END AS quarter,
  SUM(CASE WHEN kind = 'charge' AND status = 'succeeded' THEN amount
           WHEN kind = 'refund' AND status = 'succeeded' THEN -amount ELSE 0 END) AS net_revenue
FROM payments
GROUP BY 1;

-- Dashboard 30-Day Retention Query (includes post-1-Aug onboarding events & all cohorts)
SELECT
  CASE WHEN signup_at < '2026-07-01' THEN 'Q2' ELSE 'Q3' END AS quarter,
  AVG(retained_any_event_30d) AS retention_30d
FROM workspace_retention_summary
GROUP BY 1;
