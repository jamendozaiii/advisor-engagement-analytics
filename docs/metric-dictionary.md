# Metric dictionary

These definitions are implemented **once**, in [`metrics_firm_monthly`](../transform/models/marts/metrics/metrics_firm_monthly.sql) (one row per firm per month), and every report reads from that table. If a number on any page disagrees with this dictionary, the report is wrong, not the definition.

**Rule for longer periods:** never average monthly ratios. The table stores the counts behind every ratio, so a quarter's seat utilisation is `sum(active_advisors) ÷ sum(contracted_seats)`, not the average of three monthly percentages. Every ratio is also tested to stay between 0 and 1.

Conventions:
- All metrics exclude the internal QA account.
- Time is reported in UTC unless stated otherwise.
- "Period" means the reporting window selected on the page (month, quarter or trailing 12 months).

## Adoption

| Metric | Definition | Why it matters |
|---|---|---|
| **Licensed seats** | Contracted seats on the firm's contract in effect at period end | The denominator for adoption |
| **Activated advisors** | Advisors who have activated their platform account (ever), excluding those who departed before period start | Shows onboarding progress |
| **Active advisors** | Activated advisors who submitted at least one post *or* sent at least one client message in the period | Core health metric: are people using it? |
| **Activation rate** | Activated advisors ÷ advisors on roster | Onboarding effectiveness |
| **Active rate** | Active advisors ÷ activated advisors | Ongoing engagement |
| **Seat utilisation** | Active advisors ÷ licensed seats | What the client is paying for vs. using; key renewal signal |

## Content & presence

| Metric | Definition | Why it matters |
|---|---|---|
| **Posts published** | Posts with a published timestamp in the period | Output volume |
| **Posts per active advisor** | Posts published ÷ active advisors | Depth of engagement |
| **Impressions** | Sum of impressions on posts published in the period | Reach |
| **Engagement rate** | (reactions + comments + shares) ÷ impressions | Content resonance |
| **Click-through rate (CTR)** | Clicks ÷ impressions | Audience action |
| **Library share** | Posts using library or firm-curated content ÷ all posts | How much the content library drives activity |
| **Campaign participation** | Posts tagged to a live campaign ÷ posts published during campaign windows | Campaign reach across the advisor base *(planned)* |

## Compliance

| Metric | Definition | Why it matters |
|---|---|---|
| **Posts reviewed** | Review events with a decision in the period | Review workload |
| **Auto-approval share** | Auto-approved reviews ÷ posts reviewed | Pre-approved content reduces review burden |
| **Manual review turnaround (median)** | Median hours from submission to decision, manual reviews only | Speed advisors experience |
| **Within-SLA rate** | Manual reviews decided within 24 hours ÷ manual reviews | Operational target (the 24-hour SLA is a project assumption) |
| **Rejection rate** | Rejected ÷ manual reviews | Content quality and training needs |
| **Returned-for-edits rate** | Returned for edits ÷ manual reviews | Fixable issues caught by review |
| **Top flag reasons** | Count of non-approved decisions by flag reason | Where advisor training should focus |
| **Messages flagged** | Client messages flagged by the keyword lexicon ÷ all client messages | Supervision workload for texting |

## Outcomes

| Metric | Definition | Why it matters |
|---|---|---|
| **Leads** | Leads created in the period | Business generated through digital channels |
| **Meetings booked** | Leads with a meeting booked | Pipeline quality |
| **Lead-to-client rate** | Leads that became clients ÷ leads | Ultimate value proof in business reviews |
