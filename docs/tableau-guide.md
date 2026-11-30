# Rebuilding a dashboard in Tableau Public

The pipeline publishes BI-ready extracts with the site, so any BI tool can use the governed numbers:

| File | Grain | Download |
|---|---|---|
| `firm_monthly_metrics.csv` | One row per firm per month, every governed metric plus its counts | [download](https://jamendozaiii.github.io/advisor-engagement-analytics/data/firm_monthly_metrics.csv) |
| `posts.csv` | One row per post, Oct 2025 – Sep 2026 | [download](https://jamendozaiii.github.io/advisor-engagement-analytics/data/posts.csv) |

Below is a build guide for an **Adoption & Renewal Risk** dashboard in [Tableau Public](https://public.tableau.com/) (free).

## 1. Connect

1. Download `firm_monthly_metrics.csv`.
2. Tableau Public → **Connect → Text file** → choose the file.
3. Check that `month_start` is a **Date** and the count columns are **Number (whole)**.

## 2. Calculated fields: ratios from counts, never averages

The extract includes ready-made ratio columns, but **don't average them**. Averaging twelve monthly percentages weights a 50-seat firm the same as a 500-seat firm. Rebuild each ratio from its counts, which is the same rule the [metric dictionary](metric-dictionary.md) sets:

| Name | Formula |
|---|---|
| `Seat Utilisation` | `SUM([active_advisors]) / SUM([contracted_seats])` |
| `Within SLA Rate` | `SUM([manual_reviews_within_sla]) / SUM([manual_reviews])` |
| `Engagement Rate` | `SUM([engagements]) / SUM([impressions])` |
| `Is Current Year` | `[month_start] >= #2025-10-01#` |
| `Utilisation CY` | `SUM(IF [Is Current Year] THEN [active_advisors] END) / SUM(IF [Is Current Year] THEN [contracted_seats] END)` |
| `Utilisation PY` | `SUM(IF NOT [Is Current Year] THEN [active_advisors] END) / SUM(IF NOT [Is Current Year] THEN [contracted_seats] END)` |
| `Utilisation YoY (pts)` | `([Utilisation CY] - [Utilisation PY]) * 100` |
| `Renewal Health` | `IF [Utilisation YoY (pts)] <= -5 OR [Utilisation CY] < 0.35 THEN "Risk" ELSEIF [Utilisation YoY (pts)] < 2 THEN "Watch" ELSE "Healthy" END` |

Format the rate fields as **Percentage, 1 decimal**.

## 3. Sheets

1. **Utilisation trend.** `MONTH(month_start)` on Columns, `Seat Utilisation` on Rows, `segment` on Color. Line chart.
2. **Client scorecard.** `firm_name` on Rows; `Utilisation CY`, `Utilisation YoY (pts)` and `Within SLA Rate` as columns (Measure Names / Measure Values); `Renewal Health` on Color. Sort by `Utilisation YoY (pts)`, ascending.
3. **Seats vs active.** `firm_name` on Rows, a dual axis of `SUM(contracted_seats)` and `SUM(active_advisors)` for the latest month (filter `month_start` to Sep 2026).

## 4. Dashboard

- Size: **Automatic**.
- Scorecard on the left, trend top right, seats vs active bottom right.
- Use the scorecard as a filter (**Use as Filter**), so clicking a client filters the other two sheets.
- Add a text box: *"Source: governed metrics table, github.com/jamendozaiii/advisor-engagement-analytics"*.

## 5. Check before publishing

Your Tableau numbers must match the [live portfolio page](https://jamendozaiii.github.io/advisor-engagement-analytics/). For example, the at-risk client's current-year utilisation and YoY change should be identical. If they differ, a ratio is being averaged somewhere.

Publish with **File → Save to Tableau Public**, then link the dashboard from the main README.
