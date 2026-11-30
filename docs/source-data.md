# Source data

All data is produced by [`generator/generate_data.py`](../generator/generate_data.py). It simulates exports from three systems at a fictional company, **Quillmark**, covering **Oct 2024 – Sep 2026** (two full years, so year-over-year comparisons work).

## Tables

| Raw table | Grain | Approx. rows |
|---|---|---|
| `raw.crm__accounts` | One row per client firm (incl. one internal test account) | 15 |
| `raw.crm__contract_changes` | One row per contract event (new, renewal, expansion, contraction) | ~60 |
| `raw.platform__advisors` | One row per advisor seat | ~3,100 |
| `raw.platform__campaigns` | One row per firm marketing campaign | ~140 |
| `raw.platform__content_library` | One row per shareable content item | ~530 |
| `raw.platform__posts` | One row per social post submitted | ~105,000 |
| `raw.platform__post_metrics` | Engagement snapshot per published post | ~97,000 |
| `raw.platform__client_messages` | One row per client text message | ~64,000 |
| `raw.platform__leads` | One row per lead attributed to an advisor | ~2,400 |
| `raw.compliance__review_events` | One row per compliance review of a post | ~104,000 |

## Built-in patterns (so the analysis has something to find)

- **Firm trajectories.** Some firms grow adoption over time, some stay flat and some decline. Growing firms add seats (and new advisors) at renewal; declining firms cut seats and lose advisors, which feeds the renewal-risk view.
- **Roster follows the contract.** Firms fill most, not all, of their contracted seats, so seat utilisation stays realistic.
- **Two review paths.** Pre-approved library content is auto-approved in seconds. Advisor-original content goes to manual review, which takes hours, varies by firm and runs longer for weekend submissions.
- **Tenure drift.** Newly activated advisors start keen and settle to a lower activity plateau over about six months, which produces a realistic cohort-retention curve.
- **Content resonance.** Themes differ in engagement, and advisors' own posts engage best but always need manual review.
- **Seasonality.** Posting rises during tax season and year-end.
- **Campaign lift.** Posts that are part of a campaign get slightly higher click-through.

## Deliberate messiness (handled in dbt staging)

| Issue | Example | Fix in staging |
|---|---|---|
| Duplicate rows | ~0.6% of posts re-sent in a second export batch | Deduplicate on `post_id` |
| Category drift | `LinkedIn`, `linkedin`, `LINKEDIN ` | Trim and standardise |
| Mixed timestamp offsets | `...Z` (UTC) vs `...-05:00` (US/Eastern) | Convert everything to UTC |
| Internal test account | `Quillmark QA Sandbox` | Exclude from all reporting |
| Missing values | Advisors without a region; advisors who never activated | Explicit "Unknown" / null handling |
| Late-arriving facts | Reviews still pending at extract time | Kept, flagged as pending |
