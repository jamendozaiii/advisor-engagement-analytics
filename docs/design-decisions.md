# Design decisions

Each decision below is written as the problem, the choice, and the trade-off. These are the questions a reviewer is most likely to ask about this project.

---

### 1. Load everything as text, type it in dbt

**Problem.** Source exports drift: new columns, odd date formats, a stray value in a numeric field. If the loader enforces types, one bad row breaks the whole pipeline at 6am.
**Choice.** The loader lands every column as text plus `_source_file` and `_loaded_at`. All casting happens in dbt staging, in version-controlled SQL with tests.
**Trade-off.** Staging models are slightly longer, but every typing rule is visible, reviewable and tested, and raw data can always be reloaded.

### 2. One governed metrics table

**Problem.** When each dashboard computes "active advisor" its own way, numbers disagree between pages and people stop trusting all of them.
**Choice.** Every metric is defined once in [`metrics_firm_monthly`](../transform/models/marts/metrics/metrics_firm_monthly.sql), matching the [metric dictionary](metric-dictionary.md). Reports only read from that table (and from `fct_posts` for breakdowns).
**Trade-off.** Adding a metric means changing the model rather than a dashboard. That friction is the point: definitions get reviewed like code.

### 3. Store counts, not just ratios

**Problem.** Averaging three monthly utilisation rates does not give the quarter's utilisation. A firm with 500 seats and one with 50 would count equally.
**Choice.** The metrics table stores the numerator and denominator behind every ratio. Longer periods are computed as `sum(numerator) ÷ sum(denominator)`. Every ratio is also tested to stay between 0 and 1.
**Trade-off.** Wider table; far fewer silent errors.

### 4. Contract history as a Type 2 slowly changing dimension

**Problem.** A firm with 535 seats today had 450 last year. Measuring last year's utilisation against today's seats understates last year and inflates the growth story.
**Choice.** `dim_firm_contracts` keeps one row per contract version with `valid_from` / `valid_to`. Each month joins to the version in effect at month end.
**Trade-off.** Slightly more complex joins, protected by a test that every firm has exactly one current version.

### 5. Advisor-month grain for adoption

**Problem.** "Active" is a status over a period, not an event, so it can't be counted directly from posts.
**Choice.** `fct_advisor_monthly_activity` has one row per advisor per month on the roster, with `is_activated` and `is_active` flags. Months before a firm became a client are excluded.
**Trade-off.** More rows than an event table, but active rates, trends and cohorts become simple sums.

### 6. Normalise every timestamp to UTC in staging

**Problem.** Review events arrive from two services, one in UTC and one with a US/Eastern offset. Mixing them skews review turnaround by 4–5 hours on half the rows.
**Choice.** A single `to_utc()` macro parses any ISO-8601 offset. A test fails the build if any turnaround goes negative, which is the usual symptom of this bug.

### 7. Exclude internal accounts once, at the dimension

**Problem.** A QA sandbox account exists in production data. Every report author would have to remember to filter it.
**Choice.** `dim_firms` excludes internal accounts (listed in `dbt_project.yml`), and every fact joins through it with an inner join, so the filter can't be forgotten.

### 8. An explainable renewal-risk rule

**Problem.** Account teams need to know which clients to call first, and they need to trust the reason.
**Choice.** A transparent rule: *risk* if seat utilisation fell 5+ points year over year or sits below 35%; *watch* if flat or less than a year of history; otherwise *healthy*. The reason is printed next to every flag.
**Trade-off.** Less sophisticated than a predictive model, but anyone can check it, challenge it and act on it. A model would be the next step once there's history of actual renewals to train on.

### 9. Tools chosen so anyone can run it

**Choice.** DuckDB, dbt Core, Python and GitHub Actions are free, and `make all` rebuilds everything from scratch in about a minute.
**At scale.** The models use dbt's cross-database macros and portable functions; the only warehouse-specific SQL (calendar spines, timestamp parsing) is isolated in dispatched macros with Snowflake versions. See [Porting to Snowflake](porting-to-snowflake.md). Reporting would move to a BI tool (Tableau, Power BI, Looker) reading the same governed metrics table.

---

### 10. A semantic layer, reconciled against the governed table

**Problem.** Dashboards read the governed table, but BI tools and AI assistants work best when they can ask for a metric *by name* ("seat utilisation by segment by quarter") instead of writing SQL that can drift.
**Choice.** The same definitions are expressed in the [dbt Semantic Layer](../transform/models/semantic/_semantic_layer.yml) (MetricFlow). A [reconciliation check](../pipelines/reconcile_semantic_layer.py) runs in CI and fails the build if the semantic layer and the governed table ever disagree.
**What it caught.** The first version counted compliance reviews by *submission* date; the dictionary says *decision* date. Quarterly SLA rates were off by up to 0.2 points, small enough that nobody would have noticed on a dashboard. The check flagged it, and both now attribute reviews to the decision date and posts to the publish date.

### 11. Incremental posts model with a late-arriving-data lookback

**Problem.** `fct_posts` is the largest table and grows every day. Rebuilding all history on each run gets slower and costs more as volume grows.
**Choice.** The model is incremental: each run reprocesses only posts created in the last 14 days and merges them on `post_id`. The lookback exists because facts arrive late. A Friday post may be reviewed Monday, and its engagement keeps climbing for days.
**Proof.** A CI check re-runs the model incrementally on top of a full build and fails if the row count or content checksum changes.
**Trade-off.** Anything that changes after 14 days (rare here) needs a scheduled `--full-refresh`.

## What I'd do next

- Point a BI tool or an AI assistant at the semantic layer so people can ask questions in plain language, limited to governed metrics.
- Add a predictive renewal-risk model once there's renewal outcome data.
