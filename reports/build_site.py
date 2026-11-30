"""
Build the static report site from the warehouse.

    site/index.html                 Portfolio overview: every client, YoY health, renewal-risk flag
    site/review/<firm_id>.html      Client Business Review (current 12 months vs prior 12 months)

All headline numbers come from the governed table marts.metrics_firm_monthly,
re-aggregated from counts (never by averaging ratios). Content and compliance
breakdowns come from marts.fct_posts.

Usage:
    python reports/build_site.py --warehouse warehouse/quillmark.duckdb --out site
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

import duckdb

CUR = ("2025-10-01", "2026-09-30")   # current reporting window
PREV = ("2024-10-01", "2025-09-30")  # prior-year comparison

CSS = """
:root{--bg:#f7f7f5;--card:#fff;--ink:#1d1d1b;--muted:#6b6b66;--line:#e4e3de;
--accent:#2f5d8a;--good:#2e7d4f;--bad:#b23b3b;--warn:#a86b00}
@media (prefers-color-scheme:dark){:root{--bg:#161614;--card:#1f1f1c;--ink:#ecebe6;
--muted:#a3a29b;--line:#34332f;--accent:#7fa7d1;--good:#6cc08f;--bad:#e27b7b;--warn:#e0a84a}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);
font:15px/1.5 -apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif}
main{max-width:1080px;margin:0 auto;padding:32px 16px 64px}
h1{font-size:28px;margin:0 0 4px}h2{font-size:18px;margin:40px 0 12px}
.sub{color:var(--muted);margin:0 0 24px}.note{color:var(--muted);font-size:13px}
.grid{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(160px,1fr))}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px}
.kpi .label{color:var(--muted);font-size:13px}.kpi .value{font-size:26px;font-weight:600;margin:2px 0}
.up{color:var(--good)}.down{color:var(--bad)}.flat{color:var(--muted)}
.two{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(320px,1fr))}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{text-align:left;padding:8px 6px;border-bottom:1px solid var(--line)}
th{color:var(--muted);font-weight:500}td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
a{color:var(--accent)}.pill{display:inline-block;padding:1px 8px;border-radius:999px;font-size:12px;border:1px solid}
.risk{color:var(--bad)}.watch{color:var(--warn)}.healthy{color:var(--good)}
ul.insights li{margin-bottom:8px}canvas{max-height:280px}
footer{margin-top:48px;color:var(--muted);font-size:13px}
"""
CHARTJS = "https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"


NAV = [("index.html", "Client portfolio"), ("adoption.html", "Adoption"), ("content.html", "Content & campaigns"),
       ("compliance.html", "Compliance operations"),
       ("dbt-docs/index.html", "Data model & lineage")]


def page(title: str, body: str, charts: bool = False, root: str = "") -> str:
    script = f'<script src="{CHARTJS}"></script>' if charts else ""
    nav = " · ".join(f'<a href="{root}{href}">{label}</a>' for href, label in NAV)
    body = f'<p class="note">{nav}</p>' + body
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='14' fill='%232f5d8a'/%3E%3Cpath d='M46 14c-14 2-24 12-28 30l-4 8 8-4c3-7 8-12 14-15-5 1-9 4-12 8 3-12 11-20 22-27z' fill='%23fff'/%3E%3C/svg%3E"><style>{CSS}</style>{script}</head>
<body><main>{body}
<footer>Quillmark is a fictional company; all data is synthetic.
Built with Python, DuckDB and dbt — <a href="https://github.com/jamendozaiii/advisor-engagement-analytics">source on GitHub</a>.</footer>
</main></body></html>"""


def pct(x):  return "–" if x is None else f"{x*100:.1f}%"
def num(x):  return "–" if x is None else f"{x:,.0f}"
def ratio(n, d): return None if not d else n / d


def delta(cur, prev, is_rate=False):
    if cur is None or prev is None or (not is_rate and prev == 0):
        return '<span class="flat">no prior-year data</span>'
    if is_rate:
        d = (cur - prev) * 100
        txt, val = f"{d:+.1f} pts vs prior year", d
    else:
        d = (cur - prev) / prev * 100
        txt, val = f"{d:+.0f}% vs prior year", d
    cls = "up" if val > 0.5 else "down" if val < -0.5 else "flat"
    return f'<span class="{cls}">{txt}</span>'


def window_totals(con, firm_id, window):
    return con.execute("""
        select sum(active_advisors), sum(contracted_seats), sum(posts_published),
               sum(impressions), sum(engagements), sum(clicks),
               sum(manual_reviews), sum(manual_reviews_within_sla),
               sum(auto_approvals), sum(reviews_decided),
               sum(leads), sum(meetings_booked), sum(new_clients),
               count(*) filter (where contracted_seats is not null)
        from marts.metrics_firm_monthly
        where firm_id = ? and month_start between ? and ?
    """, [firm_id, *window]).fetchone()


def summarise(t):
    (active, seats, posts, imp, eng, clicks, man, sla, auto, dec,
     leads, meet, clients, months) = t
    return {
        "utilisation": ratio(active, seats), "posts": posts, "impressions": imp,
        "engagement_rate": ratio(eng, imp), "ctr": ratio(clicks, imp),
        "sla": ratio(sla, man), "auto_share": ratio(auto, dec),
        "leads": leads, "meetings": meet, "clients": clients,
        "lead_to_client": ratio(clients, leads), "months": months or 0,
    }


def health(cur, prev):
    """Simple, explainable renewal-risk rule."""
    if prev["months"] < 12:
        return "watch", "New client — less than a full prior year"
    if cur["utilisation"] is None:
        return "watch", "No activity"
    change = cur["utilisation"] - prev["utilisation"]
    if change <= -0.05 or cur["utilisation"] < 0.35:
        return "risk", f"Seat utilisation {pct(cur['utilisation'])} ({change*100:+.1f} pts YoY)"
    if change < 0.02:
        return "watch", f"Utilisation flat ({change*100:+.1f} pts YoY)"
    return "healthy", f"Utilisation up {change*100:+.1f} pts YoY"


def build_review(con, firm, out_dir):
    fid = firm["firm_id"]
    cur = summarise(window_totals(con, fid, CUR))
    prev = summarise(window_totals(con, fid, PREV))

    trend = con.execute("""
        select strftime(month_start, '%b %Y'), active_advisors, contracted_seats,
               round(100 * within_sla_rate, 1)
        from marts.metrics_firm_monthly where firm_id = ? order by month_start
    """, [fid]).fetchall()

    themes = con.execute("""
        select coalesce(content_theme, 'Advisor-original'), count(*),
               sum(reactions + comments + shares) / nullif(sum(impressions), 0)
        from marts.fct_posts
        where firm_id = ? and published_at between ? and ?
        group by 1 having count(*) >= 30 order by 3 desc
    """, [fid, *CUR]).fetchall()

    channels = con.execute("""
        select channel, count(*), sum(clicks) / nullif(sum(impressions), 0)
        from marts.fct_posts where firm_id = ? and published_at between ? and ?
        group by 1 order by 2 desc
    """, [fid, *CUR]).fetchall()

    flags = con.execute("""
        select flag_reason, count(*) from marts.fct_posts
        where firm_id = ? and reviewed_at between ? and ? and flag_reason is not null
        group by 1 order by 2 desc
    """, [fid, *CUR]).fetchall()

    # ---- Rule-based insights: the "so what" a consultant would add ----
    insights = []
    if cur["utilisation"] is not None and prev["utilisation"] is not None:
        d = (cur["utilisation"] - prev["utilisation"]) * 100
        word = "grew" if d > 0 else "fell"
        insights.append(f"Seat utilisation {word} {abs(d):.1f} points to {pct(cur['utilisation'])}.")
    lib = [t for t in themes if t[0] != "Advisor-original"]
    orig = next((t for t in themes if t[0] == "Advisor-original"), None)
    if orig and lib and orig[2] > lib[0][2]:
        insights.append(f"Advisors' own posts out-engaged library content ({pct(orig[2])} vs "
                        f"{pct(lib[0][2])} for the best library theme) — worth coaching more advisors to post in their own words.")
    if lib:
        insights.append(f"Of the library themes, <b>{html.escape(lib[0][0])}</b> earned the highest engagement rate "
                        f"({pct(lib[0][2])}) and <b>{html.escape(lib[-1][0])}</b> the lowest ({pct(lib[-1][2])}). "
                        "Feature the top theme in next quarter's campaigns.")
    if cur["sla"] is not None and cur["sla"] < 0.75:
        insights.append(f"Only {pct(cur['sla'])} of manual reviews met the 24-hour target. "
                        f"Pre-approved content is auto-approved in seconds ({pct(cur['auto_share'])} of reviews "
                        "this year) — expanding the pre-approved library is the fastest way to cut wait times.")
    if flags:
        insights.append(f"The most common compliance issue was <b>{html.escape(flags[0][0].lower())}</b> "
                        f"({flags[0][1]} posts). A short advisor refresher on this topic would reduce rework.")
    if cur["leads"]:
        insights.append(f"Digital channels generated {num(cur['leads'])} leads and "
                        f"{num(cur['clients'])} new clients ({pct(cur['lead_to_client'])} conversion).")

    kpis = [
        ("Seat utilisation", pct(cur["utilisation"]), delta(cur["utilisation"], prev["utilisation"], True)),
        ("Posts published", num(cur["posts"]), delta(cur["posts"], prev["posts"])),
        ("Impressions", num(cur["impressions"]), delta(cur["impressions"], prev["impressions"])),
        ("Engagement rate", pct(cur["engagement_rate"]), delta(cur["engagement_rate"], prev["engagement_rate"], True)),
        ("Reviews within 24h", pct(cur["sla"]), delta(cur["sla"], prev["sla"], True)),
        ("New clients from digital", num(cur["clients"]), delta(cur["clients"], prev["clients"])),
    ]
    kpi_html = "".join(f'<div class="card kpi"><div class="label">{l}</div>'
                       f'<div class="value">{v}</div><div class="note">{d}</div></div>' for l, v, d in kpis)

    rows = lambda data, fmt: "".join(
        "<tr>" + "".join(f'<td class="{c}">{f(v)}</td>' for (c, f), v in zip(fmt, r)) + "</tr>" for r in data)
    theme_tbl = rows(themes, [("", html.escape), ("num", num), ("num", pct)])
    chan_tbl = rows(channels, [("", html.escape), ("num", num), ("num", pct)])
    flag_tbl = rows(flags, [("", html.escape), ("num", num)])

    chart_data = json.dumps({
        "labels": [t[0] for t in trend],
        "active": [t[1] for t in trend],
        "seats": [t[2] for t in trend],
        "sla": [t[3] for t in trend],
    })

    body = f"""
<h1>{html.escape(firm['firm_name'])} — Business Review</h1>
<p class="sub">{html.escape(firm['segment'])} · {firm['current_tier']} tier · {num(firm['current_contracted_seats'])} seats ·
Oct 2025 – Sep 2026 compared with Oct 2024 – Sep 2025</p>

<div class="grid">{kpi_html}</div>

<h2>Key takeaways</h2>
<div class="card"><ul class="insights">{''.join(f'<li>{i}</li>' for i in insights)}</ul></div>

<h2>Adoption</h2>
<div class="card"><canvas id="adoption"></canvas>
<p class="note">Active advisors (posted or messaged a client that month) against contracted seats in effect that month.</p></div>

<h2>Content &amp; presence</h2>
<div class="two">
<div class="card"><table><tr><th>Theme</th><th class="num">Posts</th><th class="num">Engagement rate</th></tr>{theme_tbl}</table></div>
<div class="card"><table><tr><th>Channel</th><th class="num">Posts</th><th class="num">Click-through</th></tr>{chan_tbl}</table></div>
</div>

<h2>Compliance</h2>
<div class="two">
<div class="card"><canvas id="sla"></canvas><p class="note">Share of manual reviews decided within 24 hours, by month.</p></div>
<div class="card"><table><tr><th>Flag reason</th><th class="num">Posts</th></tr>{flag_tbl}</table></div>
</div>

<p class="note">Definitions: see the <a href="https://github.com/jamendozaiii/advisor-engagement-analytics/blob/main/docs/metric-dictionary.md">metric dictionary</a>.</p>

<script>
const d = {chart_data};
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
Chart.defaults.color = css('--muted'); Chart.defaults.borderColor = css('--line');
new Chart(document.getElementById('adoption'), {{type:'line', data:{{labels:d.labels, datasets:[
  {{label:'Active advisors', data:d.active, borderColor:css('--accent'), backgroundColor:css('--accent'), tension:.25}},
  {{label:'Contracted seats', data:d.seats, borderColor:css('--muted'), borderDash:[6,4], pointRadius:0, stepped:true}}]}},
  options:{{responsive:true, scales:{{y:{{beginAtZero:true}}}}}}}});
new Chart(document.getElementById('sla'), {{type:'bar', data:{{labels:d.labels, datasets:[
  {{label:'% within 24h', data:d.sla, backgroundColor:css('--accent')}}]}},
  options:{{responsive:true, plugins:{{legend:{{display:false}}}}, scales:{{y:{{min:0, max:100}}}}}}}});
</script>"""
    (out_dir / "review").mkdir(parents=True, exist_ok=True)
    (out_dir / "review" / f"{fid}.html").write_text(page(f"{firm['firm_name']} — Business Review", body, charts=True, root="../"))
    return cur, prev


CHART_JS_HELPERS = """
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
Chart.defaults.color = css('--muted'); Chart.defaults.borderColor = css('--line');
const PALETTE = ['--accent', '--good', '--warn', '--bad', '--muted'].map(css);
"""


def table(headers, rows, fmts):
    head = "".join(f'<th class="{c}">{h}</th>' for h, (c, _) in zip(headers, fmts))
    body = "".join("<tr>" + "".join(f'<td class="{c}">{f(v)}</td>' for (c, f), v in zip(fmts, r)) + "</tr>"
                   for r in rows)
    return f"<table><tr>{head}</tr>{body}</table>"


def build_content(con, out):
    themes = con.execute("""
        select coalesce(content_theme, 'Advisor-original (own words)'), count(*),
               sum(reactions + comments + shares) / sum(impressions), sum(clicks) / sum(impressions)
        from marts.fct_posts where published_at between ? and ?
        group by 1 order by 3 desc""", list(CUR)).fetchall()
    channels = con.execute("""
        select channel, count(*), sum(impressions) / count(*),
               sum(reactions + comments + shares) / sum(impressions), sum(clicks) / sum(impressions)
        from marts.fct_posts where published_at between ? and ? group by 1 order by 2 desc""", list(CUR)).fetchall()
    camp = con.execute("""
        select is_campaign_post, sum(clicks) / sum(impressions), sum(reactions + comments + shares) / sum(impressions)
        from marts.fct_posts where published_at between ? and ? group by 1""", list(CUR)).fetchall()
    camp = {k: (ctr, er) for k, ctr, er in camp}
    campaigns = con.execute("""
        select c.campaign_name, f.firm_name, count(p.post_id), count(distinct p.advisor_id),
               sum(p.reactions + p.comments + p.shares) / nullif(sum(p.impressions), 0)
        from marts.fct_posts p
        join marts.dim_campaigns c using (campaign_id)
        join marts.dim_firms f on f.firm_id = c.firm_id
        where p.published_at between ? and ?
        group by all order by 4 desc limit 10""", list(CUR)).fetchall()
    trend = con.execute("""
        select strftime(month_start, '%b %Y'),
               sum(posts_published - library_posts_published), sum(library_posts_published)
        from marts.metrics_firm_monthly group by month_start order by month_start""").fetchall()

    orig = themes[0] if themes and themes[0][0].startswith("Advisor") else None
    lift = (camp[True][0] / camp[False][0] - 1) if True in camp and False in camp else None
    insights = []
    if orig:
        insights.append(f"Posts in advisors' own words earn the highest engagement ({pct(orig[2])}) — "
                        "but every one needs manual compliance review. Coaching advisors on compliant "
                        "personal posts is the biggest presence lever.")
    lib = [t for t in themes if not t[0].startswith("Advisor")]
    if lib:
        insights.append(f"Among library themes, <b>{html.escape(lib[0][0])}</b> leads ({pct(lib[0][2])}) "
                        f"and <b>{html.escape(lib[-1][0])}</b> trails ({pct(lib[-1][2])}). "
                        "Rebalance the library toward what audiences respond to.")
    if lift is not None:
        insights.append(f"Campaign posts get {lift*100:.0f}% higher click-through than non-campaign posts.")

    body = f"""
<h1>Content &amp; Campaign Performance</h1>
<p class="sub">All clients · Oct 2025 – Sep 2026 · what builds advisors' online presence</p>
<h2>Key takeaways</h2>
<div class="card"><ul class="insights">{''.join(f'<li>{i}</li>' for i in insights)}</ul></div>
<h2>Engagement by content theme</h2>
<div class="card"><canvas id="themes"></canvas></div>
<h2>Channels</h2>
<div class="card" style="overflow-x:auto">{table(["Channel", "Posts", "Avg. impressions", "Engagement rate", "Click-through"], channels,
    [("", html.escape), ("num", num), ("num", num), ("num", pct), ("num", pct)])}</div>
<h2>Top campaigns by advisor participation</h2>
<div class="card" style="overflow-x:auto">{table(["Campaign", "Client", "Posts", "Advisors", "Engagement rate"], campaigns,
    [("", html.escape), ("", html.escape), ("num", num), ("num", num), ("num", pct)])}</div>
<h2>Where posts come from</h2>
<div class="card"><canvas id="source"></canvas>
<p class="note">Library = third-party or firm-curated content, usually pre-approved.</p></div>
<script>{CHART_JS_HELPERS}
const t = {json.dumps([[r[0], round(r[2] * 100, 2)] for r in themes])};
new Chart(document.getElementById('themes'), {{type:'bar', data:{{labels:t.map(r=>r[0]), datasets:[
  {{label:'Engagement rate %', data:t.map(r=>r[1]), backgroundColor:t.map((r,i)=>i===0?PALETTE[1]:PALETTE[0])}}]}},
  options:{{indexAxis:'y', plugins:{{legend:{{display:false}}}}}}}});
const s = {json.dumps([[r[0], r[1], r[2]] for r in trend])};
new Chart(document.getElementById('source'), {{type:'bar', data:{{labels:s.map(r=>r[0]), datasets:[
  {{label:'Advisor-original', data:s.map(r=>r[1]), backgroundColor:PALETTE[1]}},
  {{label:'Library', data:s.map(r=>r[2]), backgroundColor:PALETTE[0]}}]}},
  options:{{scales:{{x:{{stacked:true}}, y:{{stacked:true}}}}}}}});
</script>"""
    (out / "content.html").write_text(page("Content & Campaign Performance", body, charts=True))
    print("  content.html")


def build_adoption(con, out):
    ks = [0, 1, 2, 3, 6, 9, 12]
    cohorts = con.execute(f"""
        with a as (
            select advisor_id, date_trunc('quarter', activated_date) as cohort, activated_date
            from marts.dim_advisors where activated_date between date '2024-10-01' and date '2026-06-30'
        ),
        m as (
            select a.cohort, f.advisor_id, f.is_active,
                   date_diff('month', date_trunc('month', a.activated_date), f.month_start) as k
            from marts.fct_advisor_monthly_activity f join a using (advisor_id)
        )
        select strftime(cohort, '%Y') || ' Q' || quarter(cohort), count(distinct advisor_id),
               {", ".join(f"avg(is_active::int) filter (where k = {k})" for k in ks)}
        from m group by cohort order by cohort""").fetchall()
    overall = con.execute(f"""
        with a as (select advisor_id, activated_date from marts.dim_advisors
                   where activated_date between date '2024-10-01' and date '2026-06-30'),
        m as (select f.is_active, date_diff('month', date_trunc('month', a.activated_date), f.month_start) as k
              from marts.fct_advisor_monthly_activity f join a using (advisor_id))
        select {", ".join(f"avg(is_active::int) filter (where k = {k})" for k in ks)} from m""").fetchone()
    funnel = con.execute("""
        select sum(contracted_seats), sum(roster_advisors), sum(activated_advisors), sum(active_advisors)
        from marts.metrics_firm_monthly where month_start = date '2026-09-01'""").fetchone()
    segments = con.execute("""
        select f.segment, median(a.days_to_activate), avg(a.has_activated::int), count(*)
        from marts.dim_advisors a join marts.dim_firms f using (firm_id)
        where a.departed_date is null group by 1 order by 2""").fetchall()

    def cell(v):
        if v is None:
            return '<td class="num"></td>'
        alpha = 0.12 + 0.6 * max(0, min(1, (v - 0.3) / 0.65))
        return (f'<td class="num" style="background:color-mix(in srgb, var(--accent) {alpha*100:.0f}%, transparent)">'
                f'{v*100:.0f}%</td>')
    head = "".join(f'<th class="num">Month {k}</th>' for k in ks)
    rows = "".join(f"<tr><td>{c}</td><td class='num'>{n}</td>{''.join(cell(v) for v in vals)}</tr>"
                   for c, n, *vals in cohorts)
    rows += f"<tr><td><b>All cohorts</b></td><td></td>{''.join(cell(v) for v in overall)}</tr>"

    seats, roster, activated, active = funnel
    insights = []
    if overall[0] and overall[ks.index(6)]:
        insights.append(f"New advisors start strong — {pct(overall[0])} are active in their first month — then settle to "
                        f"{pct(overall[ks.index(6)])} by month 6. The first 90 days are when adoption programs pay off most.")
    insights.append(f"In Sep 2026, {num(active)} of {num(seats)} contracted seats were in active use ({pct(active / seats)}). "
                    f"{num(roster - activated)} advisors on rosters have never activated — the cheapest adoption win available.")
    if segments and segments[-1][1] - segments[0][1] >= 7:
        insights.append(f"<b>{html.escape(segments[0][0])}</b> firms activate advisors fastest (median {segments[0][1]:.0f} days); "
                        f"<b>{html.escape(segments[-1][0])}</b> slowest ({segments[-1][1]:.0f} days).")
    elif segments:
        insights.append(f"Time to activate is similar across segments (median {segments[0][1]:.0f}–{segments[-1][1]:.0f} days), "
                        "so onboarding speed isn't where segments differ — ongoing engagement is.")

    stages = [("Contracted seats", seats), ("Advisors on roster", roster), ("Activated", activated), ("Active this month", active)]
    funnel_html = "".join(
        f'<div style="margin:8px 0"><div class="note">{label} — <b>{num(v)}</b></div>'
        f'<div style="height:18px;border-radius:4px;background:var(--accent);width:{100 * v / seats:.0f}%"></div></div>'
        for label, v in stages)

    body = f"""
<h1>Adoption</h1>
<p class="sub">All clients · are advisors using what their firms pay for, and do they stick with it?</p>
<h2>Key takeaways</h2>
<div class="card"><ul class="insights">{''.join(f'<li>{i}</li>' for i in insights)}</ul></div>
<h2>Seat funnel — September 2026</h2>
<div class="card">{funnel_html}</div>
<h2>Cohort retention</h2>
<div class="card" style="overflow-x:auto"><table><tr><th>Activated in</th><th class="num">Advisors</th>{head}</tr>{rows}</table>
<p class="note">Share of each activation cohort active N months after activating. Read across a row to see a cohort settle;
read down a column to compare cohorts. Blank cells haven't happened yet.</p></div>
<h2>Time to activate</h2>
<div class="card">{table(["Segment", "Median days to activate", "Activated", "Current advisors"], segments,
    [("", html.escape), ("num", lambda v: f"{v:.0f}"), ("num", pct), ("num", num)])}</div>"""
    (out / "adoption.html").write_text(page("Adoption", body))
    print("  adoption.html")


def build_compliance(con, out):
    monthly = con.execute("""
        select strftime(month_start, '%b %Y'), sum(manual_reviews), sum(auto_approvals),
               100.0 * sum(manual_reviews_within_sla) / nullif(sum(manual_reviews), 0)
        from marts.metrics_firm_monthly group by month_start order by month_start""").fetchall()
    by_day = con.execute("""
        select strftime(submitted_at, '%A'), dayofweek(submitted_at) as d,
               median(review_turnaround_hours), avg(is_within_sla::int)
        from marts.fct_posts where review_type = 'manual' and reviewed_at between ? and ?
        group by 1, 2 order by (d + 6) % 7""", list(CUR)).fetchall()
    firms = con.execute("""
        select f.firm_name, count(*), median(p.review_turnaround_hours), avg(p.is_within_sla::int),
               avg((p.review_decision = 'rejected')::int)
        from marts.fct_posts p join marts.dim_firms f using (firm_id)
        where p.review_type = 'manual' and p.reviewed_at between ? and ?
        group by 1 order by 4""", list(CUR)).fetchall()
    flags = con.execute("""
        select flag_reason, count(*), 100.0 * count(*) / sum(count(*)) over ()
        from marts.fct_posts where flag_reason is not null and reviewed_at between ? and ?
        group by 1 order by 2 desc""", list(CUR)).fetchall()

    wk = [r for r in by_day if r[1] in (0, 6)]
    wd = [r for r in by_day if r[1] not in (0, 6)]
    insights = []
    if wk and wd:
        insights.append(f"Weekend submissions wait a median {sum(r[2] for r in wk)/len(wk):.0f} hours vs "
                        f"{sum(r[2] for r in wd)/len(wd):.0f} on weekdays. Light weekend coverage or "
                        "scheduled posting would close most of the SLA gap.")
    if firms:
        lo, hi = firms[0], firms[-1]
        if hi[3] - lo[3] > 0.15:
            insights.append(f"Review speed varies widely by client: {html.escape(hi[0])} meets the 24-hour target "
                            f"{pct(hi[3])} of the time vs {pct(lo[3])} at {html.escape(lo[0])}.")
        else:
            insights.append(f"Every client meets the 24-hour target between {pct(lo[3])} and {pct(hi[3])} of the time — "
                            "the SLA gap is about <i>when</i> posts are submitted, not which review team handles them.")
    if flags:
        insights.append(f"<b>{html.escape(flags[0][0])}</b> drives {flags[0][2]:.0f}% of all flags — "
                        "a single training topic with the biggest payoff.")

    body = f"""
<h1>Compliance Operations</h1>
<p class="sub">All clients · Oct 2025 – Sep 2026 · is review keeping up with advisor activity?</p>
<h2>Key takeaways</h2>
<div class="card"><ul class="insights">{''.join(f'<li>{i}</li>' for i in insights)}</ul></div>
<h2>Review volume and SLA</h2>
<div class="card"><canvas id="vol"></canvas>
<p class="note">Bars: reviews decided per month. Line: share of manual reviews decided within 24 hours.</p></div>
<div class="two">
<div><h2>By day submitted</h2><div class="card">{table(["Day", "Median hours", "Within 24h"], [(r[0], r[2], r[3]) for r in by_day],
    [("", html.escape), ("num", lambda v: f"{v:.1f}"), ("num", pct)])}</div></div>
<div><h2>Flag reasons</h2><div class="card">{table(["Reason", "Posts", "Share"], flags,
    [("", html.escape), ("num", num), ("num", lambda v: f"{v:.0f}%")])}</div></div>
</div>
<h2>By client</h2>
<div class="card" style="overflow-x:auto">{table(["Client", "Manual reviews", "Median hours", "Within 24h", "Rejection rate"], firms,
    [("", html.escape), ("num", num), ("num", lambda v: f"{v:.1f}"), ("num", pct), ("num", pct)])}</div>
<script>{CHART_JS_HELPERS}
const m = {json.dumps([[r[0], r[1], r[2], round(r[3] or 0, 1)] for r in monthly])};
new Chart(document.getElementById('vol'), {{data:{{labels:m.map(r=>r[0]), datasets:[
  {{type:'bar', label:'Manual reviews', data:m.map(r=>r[1]), backgroundColor:PALETTE[2], stack:'v', yAxisID:'y'}},
  {{type:'bar', label:'Auto-approved', data:m.map(r=>r[2]), backgroundColor:PALETTE[0], stack:'v', yAxisID:'y'}},
  {{type:'line', label:'% within 24h', data:m.map(r=>r[3]), borderColor:PALETTE[3], yAxisID:'y1', tension:.25}}]}},
  options:{{scales:{{x:{{stacked:true}}, y:{{stacked:true}}, y1:{{position:'right', min:0, max:100, grid:{{drawOnChartArea:false}}}}}}}}}});
</script>"""
    (out / "compliance.html").write_text(page("Compliance Operations", body, charts=True))
    print("  compliance.html")


def main(warehouse: Path, out: Path) -> None:
    con = duckdb.connect(str(warehouse), read_only=True)
    cols = ["firm_id", "firm_name", "segment", "current_tier", "current_contracted_seats"]
    firms = [dict(zip(cols, r)) for r in con.execute(
        f"select {', '.join(cols)} from marts.dim_firms order by firm_name").fetchall()]

    rows = []
    for f in firms:
        cur, prev = build_review(con, f, out)
        status, reason = health(cur, prev)
        rows.append((f, cur, prev, status, reason))
        print(f"  review/{f['firm_id']}.html  {f['firm_name']:<36} {status}")

    order = {"risk": 0, "watch": 1, "healthy": 2}
    rows.sort(key=lambda r: (order[r[3]], r[0]["firm_name"]))
    trs = "".join(
        f'<tr><td><a href="review/{f["firm_id"]}.html">{html.escape(f["firm_name"])}</a></td>'
        f'<td>{html.escape(f["segment"])}</td><td class="num">{num(f["current_contracted_seats"])}</td>'
        f'<td class="num">{pct(c["utilisation"])}</td><td class="num">{delta(c["utilisation"], p["utilisation"], True)}</td>'
        f'<td class="num">{pct(c["sla"])}</td><td class="num">{num(c["clients"])}</td>'
        f'<td><span class="pill {s}">{s}</span> <span class="note">{html.escape(r)}</span></td></tr>'
        for f, c, p, s, r in rows)
    counts = {k: sum(1 for r in rows if r[3] == k) for k in order}
    body = f"""
<h1>Quillmark — Client Portfolio</h1>
<p class="sub">Advisor engagement &amp; compliance platform · Oct 2025 – Sep 2026 vs prior year ·
{counts['risk']} at risk · {counts['watch']} to watch · {counts['healthy']} healthy</p>
<div class="card" style="overflow-x:auto"><table>
<tr><th>Client</th><th>Segment</th><th class="num">Seats</th><th class="num">Seat utilisation</th>
<th class="num">YoY</th><th class="num">Reviews &lt;24h</th><th class="num">New clients</th><th>Renewal health</th></tr>
{trs}</table></div>
<p class="note">Renewal health rule: <b>risk</b> = utilisation down 5+ points year over year or below 35%;
<b>watch</b> = flat, or less than a full prior year of data; otherwise <b>healthy</b>.
Click a client for its business review.</p>"""
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(page("Quillmark — Client Portfolio", body))
    print(f"  index.html  ({len(rows)} clients)")
    build_adoption(con, out)
    build_content(con, out)
    build_compliance(con, out)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--warehouse", type=Path, default=Path("warehouse/quillmark.duckdb"))
    p.add_argument("--out", type=Path, default=Path("site"))
    a = p.parse_args()
    main(a.warehouse, a.out)
