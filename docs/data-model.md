# Data model

The marts follow a **star schema**: facts (things that happened, at a defined grain) surrounded by dimensions (who and what they happened to). Internal test accounts are removed at the dimension level, so no fact table can accidentally include them.

```mermaid
erDiagram
    dim_firms ||--o{ dim_firm_contracts : "has versions"
    dim_firms ||--o{ dim_advisors : employs
    dim_firms ||--o{ dim_campaigns : runs
    dim_firms ||--o{ fct_firm_monthly_seats : "seats per month"
    dim_advisors ||--o{ fct_posts : submits
    dim_campaigns |o--o{ fct_posts : "tagged to"
    dim_advisors ||--o{ fct_advisor_monthly_activity : "activity per month"
    dim_firm_contracts ||--o{ fct_advisor_monthly_activity : "in effect"
```

## Tables

| Model | Grain | Used for |
|---|---|---|
| `dim_firms` | One row per client firm | Segment, modules, current contract terms |
| `dim_firm_contracts` | One row per **version** of a firm's contract (SCD Type 2) | Seats and tier *as they were at the time* |
| `dim_advisors` | One row per advisor seat | Roster, activation, days to activate |
| `dim_campaigns` | One row per campaign | Campaign performance |
| `fct_posts` | One row per submitted post | Content, engagement and compliance metrics |
| `fct_advisor_monthly_activity` | One row per advisor per month on the roster | Adoption: activated, active |
| `fct_firm_monthly_seats` | One row per firm per month | Seat utilisation denominator |

## Design decisions

**Why a Type 2 contract dimension?** A firm with 400 seats today may have had 300 a year ago. If utilisation were calculated against today's seats, last year would look worse than it was. Each month is joined to the contract version that was in effect at month end.

**Why an advisor-month grain for adoption?** "Active advisor" is a per-period status, not an event. Building one row per advisor per month makes active rates, trends and cohort views simple and consistent, and makes the definition testable in one place.

**Why exclude internal accounts in the dimensions?** Every fact joins through `dim_firms` or `dim_advisors` with an inner join. Filtering once there means no dashboard author has to remember to filter the QA account.

## Tests that protect the model

69 data tests run on every build (plus a semantic-layer reconciliation), including:

| Test | What it catches |
|---|---|
| `unique` / `not_null` on every primary key | Duplicate rows (the raw posts export really has them) |
| `relationships` | Orphaned rows, e.g. a post from an advisor who doesn't exist |
| `accepted_values` | Category drift slipping through, e.g. `linkedin` vs `LinkedIn` |
| `assert_published_posts_were_approved` | A post went live without compliance approval |
| `assert_no_negative_review_turnaround` | Timestamp timezone bugs (offsets not normalised to UTC) |
| `assert_one_current_contract_per_firm` | A broken SCD Type 2 history |
