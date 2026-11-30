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


def page(title: str, body: str, charts: bool = False) -> str:
    script = f'<script src="{CHARTJS}"></script>' if charts else ""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><style>{CSS}</style>{script}</head>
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
    if themes:
        insights.append(f"<b>{html.escape(themes[0][0])}</b> content earned the highest engagement rate "
                        f"({pct(themes[0][2])}); <b>{html.escape(themes[-1][0])}</b> the lowest. "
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
<p class="note"><a href="../index.html">← All clients</a></p>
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
    (out_dir / "review" / f"{fid}.html").write_text(page(f"{firm['firm_name']} — Business Review", body, charts=True))
    return cur, prev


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


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--warehouse", type=Path, default=Path("warehouse/quillmark.duckdb"))
    p.add_argument("--out", type=Path, default=Path("site"))
    a = p.parse_args()
    main(a.warehouse, a.out)
