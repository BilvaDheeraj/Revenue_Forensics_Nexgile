# Demo Dataset Notes (`data/`)

> **Synthetic Demo Notice:** Because no raw production repository data was provided, the files in `data/` are generated deterministically by `scripts/generate_demo_data.py` to showcase the full Nexgile Q2 Revenue Forensics pipeline and 13-slide workbench end-to-end.

## Tables
- `workspaces.parquet`: one row per workspace (`workspace_id`, `signup_at`, `country`, `plan`, `billing_cycle`, `source`, `is_test`).
- `events/*.parquet`: daily product event files (`event_id`, `workspace_id`, `event_name`, `occurred_at`, `source`).
- `subscriptions.csv`: plan price history and cancellations (`subscription_id`, `workspace_id`, `plan`, `billing_cycle`, `price`, `start_at`, `end_at`, `status`).
- `payments.csv`: charges, refunds, failed payments (`payment_id`, `workspace_id`, `subscription_id`, `kind`, `status`, `amount`, `currency`, `paid_at`).
- `experiment.csv`: onboarding test arms (`workspace_id`, `arm`, `country`, `assigned_at`).
- `referrals.csv`: referral attribution and payouts (`referral_id`, `referred_workspace_id`, `partner_id`, `link_created_at`, `payout`).
- `support_tickets.csv`: customer support ticket subjects and text (`ticket_id`, `workspace_id`, `created_at`, `region`, `subject`, `body`).
