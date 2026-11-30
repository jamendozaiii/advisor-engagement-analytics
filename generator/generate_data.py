"""
Synthetic source-system generator for Quillmark.

Quillmark is a FICTIONAL digital engagement & compliance platform for
financial advisors. Every firm, advisor, post and number produced here is
synthetic. Nothing is derived from any real company's data.

The generator imitates the exports of four operational systems:

    crm/        firms (accounts) and their contract change log
    platform/   advisors, campaigns, content library, posts, post metrics,
                client messages, leads
    compliance/ review events for every post submitted for approval

It deliberately includes the kind of messiness real exports have, so the
dbt staging layer has real work to do:

    * duplicate rows from re-sent export batches
    * inconsistent casing / whitespace in categorical fields
    * mixed timestamp offsets (UTC "Z" vs. US/Eastern offsets)
    * an internal QA/sandbox account that must be excluded from reporting
    * missing values (advisor region, never-activated advisors)
    * reviews still pending at the end of the window (late-arriving facts)

Usage:
    python generator/generate_data.py --out data/raw --seed 42
"""

from __future__ import annotations

import argparse
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from faker import Faker

# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------
WINDOW_START = date(2024, 10, 1)   # two full years so YoY comparisons work
WINDOW_END = date(2026, 9, 30)
EXTRACT_TS = datetime(2026, 10, 1, 6, 0, tzinfo=timezone.utc)

SEGMENTS = {
    "Wirehouse": (300, 450),
    "Regional Broker-Dealer": (150, 300),
    "Independent RIA Network": (80, 180),
    "Insurance & Annuities": (120, 260),
}
TIERS = ["Essentials", "Professional", "Enterprise"]
REGIONS = ["Northeast", "Southeast", "Midwest", "Southwest", "West"]
ROLES = ["Financial Advisor", "Wealth Manager", "Insurance Agent", "Associate Advisor"]
CHANNELS = ["LinkedIn", "Facebook", "X", "Instagram"]
CHANNEL_WEIGHTS = [0.58, 0.26, 0.10, 0.06]
THEMES = [
    "Retirement Planning", "Market Volatility", "Tax Season", "Estate Planning",
    "College Savings", "Women & Wealth", "Year-End Planning", "Medicare & Health",
    "Community & Events", "Firm News",
]
FLAG_REASONS = [
    "Performance or return claim", "Testimonial or endorsement",
    "Missing required disclosure", "Promissory or guarantee language",
    "Personal / off-topic content",
]
LEAD_SOURCES = ["LinkedIn", "Facebook", "Advisor Website", "Text Message", "Referral"]

# Invented place-style words, chosen so generated firm names don't match real firms
FIRM_WORDS_A = [
    "Velmont", "Tallowmere", "Brennick", "Quarrystone", "Halloway", "Merrowfield",
    "Duskhaven", "Pellbrook", "Ardenvale", "Corvane", "Larkspur Point", "Wendlecombe",
    "Thistlebury", "Oakhurst Fen", "Selwick", "Marlowe Reach",
]
FIRM_WORDS_B = [
    "Wealth", "Financial", "Capital Partners", "Advisory Group", "Securities",
    "Life & Annuity", "Private Client", "Investment Services",
]


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def month_starts(start: date, end: date) -> list[date]:
    out, d = [], date(start.year, start.month, 1)
    while d <= end:
        out.append(d)
        d = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return out


def days_in_month(d: date) -> int:
    nxt = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return (nxt - d).days


def mixed_ts(ts: pd.Series, rng: np.random.Generator, eastern_share=0.35) -> pd.Series:
    """Render UTC timestamps as ISO strings; a share use a US/Eastern offset
    (as if exported by a different service). Staging must normalise these."""
    ts = pd.to_datetime(ts, utc=True)
    use_eastern = rng.random(len(ts)) < eastern_share
    utc_str = ts.dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    eastern = ts.dt.tz_convert("America/New_York")
    east_str = eastern.dt.strftime("%Y-%m-%dT%H:%M:%S%z").str.replace(
        r"([+-]\d{2})(\d{2})$", r"\1:\2", regex=True
    )
    out = np.where(use_eastern, east_str, utc_str)
    return pd.Series(out, index=ts.index).where(ts.notna(), None)


def messy_case(values: pd.Series, rng: np.random.Generator, share=0.04) -> pd.Series:
    """Introduce casing/whitespace drift in a categorical column."""
    v = values.copy()
    idx = rng.random(len(v)) < share
    variants = [str.lower, str.upper, lambda s: f" {s} ", lambda s: f"{s} "]
    picks = rng.integers(0, len(variants), idx.sum())
    v.loc[idx] = [variants[p](s) for p, s in zip(picks, v.loc[idx])]
    return v


def uid(prefix: str, n: int, rng: np.random.Generator) -> list[str]:
    return [f"{prefix}_{uuid.UUID(int=int(rng.integers(0, 2**63)) << 64 | i).hex[:12]}"
            for i in range(n)]


# --------------------------------------------------------------------------
# Generators
# --------------------------------------------------------------------------
def gen_firms(rng: np.random.Generator) -> tuple[pd.DataFrame, pd.DataFrame]:
    n = 14
    segs = rng.choice(list(SEGMENTS), n, p=[0.2, 0.35, 0.25, 0.2])
    suffix_by_segment = {
        "Wirehouse": ["Securities", "Capital Partners", "Investment Services"],
        "Regional Broker-Dealer": ["Financial", "Investment Services", "Securities"],
        "Independent RIA Network": ["Wealth", "Advisory Group", "Private Client"],
        "Insurance & Annuities": ["Life & Annuity", "Financial"],
    }
    prefixes = rng.choice(FIRM_WORDS_A, n, replace=False)  # one firm per prefix
    names = [f"{pre} {rng.choice(suffix_by_segment[seg])}" for pre, seg in zip(prefixes, segs)]

    # Contract starts: most pre-window, a few onboard mid-window
    starts = []
    for i in range(n):
        if i < 3:
            starts.append(date(2025, 1, 1) + timedelta(days=int(rng.integers(0, 400))))
        else:
            starts.append(date(2021, 1, 1) + timedelta(days=int(rng.integers(0, 1300))))

    # Each firm gets an "adoption trajectory" used later (hidden from output)
    trajectory = rng.choice(["growing", "steady", "declining"], n, p=[0.5, 0.3, 0.2])

    firms = pd.DataFrame({
        "account_id": [f"ACC-{1000 + i}" for i in range(n)],
        "account_name": names,
        "segment": segs,
        "hq_region": rng.choice(REGIONS, n),
        "contract_start_date": starts,
        "modules": [
            ";".join(sorted(set(["social"]) | set(
                rng.choice(["sites", "texting"], int(rng.integers(0, 3)), replace=False))))
            for _ in range(n)
        ],
        "_trajectory": trajectory,
    })

    # Internal QA account — must be filtered out downstream
    qa = pd.DataFrame([{
        "account_id": "ACC-0001", "account_name": "Quillmark QA Sandbox",
        "segment": "Internal", "hq_region": "Northeast",
        "contract_start_date": date(2020, 6, 1), "modules": "sites;social;texting",
        "_trajectory": "steady",
    }])
    firms = pd.concat([qa, firms], ignore_index=True)

    # Contract change log (feeds an SCD Type 2 dimension in dbt)
    changes = []
    for _, f in firms.iterrows():
        lo, hi = SEGMENTS.get(f.segment, (10, 20))
        seats = int(rng.integers(lo, hi))
        tier = rng.choice(TIERS, p=[0.3, 0.45, 0.25])
        t = datetime.combine(f.contract_start_date, datetime.min.time(), timezone.utc)
        renewal = f.contract_start_date.replace(year=f.contract_start_date.year + 1)
        changes.append((f.account_id, t, tier, seats, renewal, "new_contract"))
        # Annual renewals; growing firms upsell, declining firms cut seats
        while renewal <= WINDOW_END:
            t = datetime.combine(renewal, datetime.min.time(), timezone.utc)
            if f._trajectory == "growing" and rng.random() < 0.6:
                seats = int(seats * rng.uniform(1.1, 1.35))
                if tier != "Enterprise" and rng.random() < 0.4:
                    tier = TIERS[TIERS.index(tier) + 1]
                reason = "expansion"
            elif f._trajectory == "declining" and rng.random() < 0.6:
                seats = int(seats * rng.uniform(0.7, 0.9))
                reason = "contraction"
            else:
                reason = "flat_renewal"
            renewal = renewal.replace(year=renewal.year + 1)
            changes.append((f.account_id, t, tier, seats, renewal, reason))
    contracts = pd.DataFrame(changes, columns=[
        "account_id", "changed_at", "tier", "contracted_seats",
        "next_renewal_date", "change_reason",
    ])
    contracts["changed_at"] = contracts["changed_at"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    return firms, contracts


def gen_advisors(firms: pd.DataFrame, contracts: pd.DataFrame,
                 rng: np.random.Generator, fake: Faker) -> pd.DataFrame:
    """Roster follows the contract: firms fill most of their seats, add
    advisors after an expansion and lose advisors around a contraction."""
    rows = []

    def new_advisor(firm, hired, onboard_from):
        activated = None
        if rng.random() > 0.12:  # ~12% never activate
            activated = onboard_from + timedelta(days=int(rng.gamma(2.0, 20)))
        departed = None
        if rng.random() < 0.06:  # background attrition
            departed = onboard_from + timedelta(days=int(rng.integers(120, 1400)))
        return {
            "advisor_id": None, "account_id": firm.account_id, "full_name": fake.name(),
            "role": rng.choice(ROLES, p=[0.55, 0.2, 0.15, 0.1])
            if firm.segment != "Insurance & Annuities"
            else rng.choice(ROLES, p=[0.2, 0.05, 0.7, 0.05]),
            "region": None if rng.random() < 0.03 else rng.choice(REGIONS),
            "hired_date": hired, "platform_activated_date": activated,
            "departed_date": departed,
            "_activity": rng.lognormal(mean=0.0, sigma=0.9),  # hidden propensity
        }

    for _, f in firms.iterrows():
        versions = contracts[contracts.account_id == f.account_id].reset_index(drop=True)
        roster = []
        for i, v in versions.iterrows():
            change_day = pd.Timestamp(v.changed_at).date()
            if i == 0:
                for _ in range(int(v.contracted_seats * rng.uniform(0.88, 0.98))):
                    hired = f.contract_start_date - timedelta(days=int(rng.integers(-200, 3000)))
                    roster.append(new_advisor(f, hired, max(hired, f.contract_start_date)))
                continue
            delta = v.contracted_seats - versions.contracted_seats[i - 1]
            if delta > 0:    # expansion: new advisors onboard in the following months
                for _ in range(int(delta * rng.uniform(0.85, 1.0))):
                    hired = change_day + timedelta(days=int(rng.integers(0, 120)))
                    roster.append(new_advisor(f, hired, hired))
            elif delta < 0:  # contraction: advisors leave around the renewal
                current = [r for r in roster
                           if r["departed_date"] is None or r["departed_date"] > change_day]
                k = min(len(current), int(-delta * rng.uniform(0.85, 1.0)))
                for j in rng.choice(len(current), k, replace=False):
                    current[j]["departed_date"] = change_day - timedelta(days=int(rng.integers(0, 60)))
        rows.extend(roster)

    adv = pd.DataFrame(rows)
    adv["departed_date"] = [d if d is not None and d <= WINDOW_END else None for d in adv.departed_date]
    adv["advisor_id"] = uid("adv", len(adv), rng)
    return adv


def engaged_prob(activity: np.ndarray, traj: np.ndarray, month_index: int,
                 activated: np.ndarray, month: date) -> np.ndarray:
    """Chance an activated advisor is active in a given month. Depends on the
    advisor's own propensity, the firm's adoption trajectory, and tenure:
    new advisors start keen, then settle to a lower plateau (the classic
    cohort-retention curve)."""
    base = 0.45 + 0.2 * np.minimum(activity, 1.5) / 1.5
    factor = np.array([trajectory_factor(t, month_index) for t in traj])
    tenure = np.array([(month - d).days / 30.4 for d in activated])
    novelty = 0.78 + 0.45 * np.exp(-np.maximum(tenure, 0) / 3.0)   # ~1.23 at start -> 0.78 plateau
    return np.clip(base * factor * novelty, 0.05, 0.95)


def gen_campaigns(firms: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    for _, f in firms.iterrows():
        if f.segment == "Internal":
            continue
        for _ in range(int(rng.integers(6, 15))):
            theme = rng.choice(THEMES[:8])
            start = WINDOW_START + timedelta(days=int(rng.integers(0, 700)))
            rows.append({
                "account_id": f.account_id,
                "campaign_name": f"{theme} {start.year} — {rng.choice(['Q1','Q2','Q3','Q4','Spotlight','Series'])}",
                "theme": theme,
                "start_date": start,
                "end_date": start + timedelta(weeks=int(rng.integers(3, 9))),
            })
    c = pd.DataFrame(rows)
    c.insert(0, "campaign_id", uid("cmp", len(c), rng))
    return c


def gen_content(firms: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    # Third-party library (pre-approved) shared across firms
    for _ in range(260):
        rows.append({"account_id": None, "theme": rng.choice(THEMES),
                     "source": "Third-party library", "pre_approved": True})
    # Firm-curated content
    for _, f in firms.iterrows():
        for _ in range(int(rng.integers(10, 30))):
            rows.append({"account_id": f.account_id, "theme": rng.choice(THEMES),
                         "source": "Firm-curated", "pre_approved": rng.random() < 0.8})
    c = pd.DataFrame(rows)
    c.insert(0, "content_id", uid("cnt", len(c), rng))
    c["created_at"] = [
        datetime.combine(WINDOW_START - timedelta(days=200), datetime.min.time(), timezone.utc)
        + timedelta(days=int(rng.integers(0, 850)), hours=int(rng.integers(0, 24)))
        for _ in range(len(c))
    ]
    c["title"] = [f"{t}: {rng.choice(['5 things to know','A quick guide','What to do now','Myths vs. facts','Checklist'])}"
                  for t in c.theme]
    return c


def trajectory_factor(traj: str, months_from_start: int) -> float:
    if traj == "growing":
        return 0.75 + 0.022 * months_from_start
    if traj == "declining":
        return max(0.35, 1.1 - 0.025 * months_from_start)
    return 1.0


def gen_posts_and_reviews(firms, advisors, campaigns, content, rng):
    months = month_starts(WINDOW_START, WINDOW_END)
    firm_traj = firms.set_index("account_id")["_trajectory"]
    firm_review_speed = {a: rng.uniform(0.6, 1.8) for a in firms.account_id}
    reviewers = {a: [f"rev_{a[-4:]}_{i:02d}" for i in range(int(rng.integers(2, 7)))]
                 for a in firms.account_id}

    lib = content[content.account_id.isna()]
    firm_content = {a: g for a, g in content.dropna(subset=["account_id"]).groupby("account_id")}
    camp_by_firm = {a: g for a, g in campaigns.groupby("account_id")}

    post_frames = []
    for m_i, m in enumerate(months):
        m_end = m + timedelta(days=days_in_month(m) - 1)
        active = advisors[
            advisors.platform_activated_date.notna()
            & (advisors.platform_activated_date <= m_end)
            & (advisors.departed_date.isna() | (advisors.departed_date >= m))
        ]
        if active.empty:
            continue
        seasonal = 1.15 if m.month in (1, 2, 3, 11, 12) else 1.0  # tax/year-end
        traj = firm_traj.reindex(active.account_id).values
        engaged = rng.random(len(active)) < engaged_prob(active._activity.values, traj, m_i, active.platform_activated_date.values, m)
        counts = engaged * np.maximum(1, rng.poisson(active._activity.values * 2.5 * seasonal))
        n = counts.sum()
        if n == 0:
            continue
        adv_idx = np.repeat(np.arange(len(active)), counts)
        df = pd.DataFrame({
            "advisor_id": active.advisor_id.values[adv_idx],
            "account_id": active.account_id.values[adv_idx],
        })
        day = rng.integers(0, days_in_month(m), n)
        # business-hours skew
        hour = np.clip(rng.normal(14, 3, n), 6, 22).astype(int)
        df["created_at"] = (pd.Timestamp(m) + pd.to_timedelta(day, "D")
                            + pd.to_timedelta(hour, "h")
                            + pd.to_timedelta(rng.integers(0, 3600, n), "s"))
        df["channel"] = rng.choice(CHANNELS, n, p=CHANNEL_WEIGHTS)
        post_frames.append(df)

    posts = pd.concat(post_frames, ignore_index=True)
    n = len(posts)
    posts.insert(0, "post_id", uid("pst", n, rng))

    # Content: ~30% advisor-original, rest from firm-curated or third-party library
    original = rng.random(n) < 0.30
    use_firm = rng.random(n) < 0.45
    content_ids = lib.content_id.values[rng.integers(0, len(lib), n)].astype(object)
    acct = posts.account_id.values
    for a, g in firm_content.items():
        mask = use_firm & (acct == a)
        content_ids[mask] = g.content_id.values[rng.integers(0, len(g), mask.sum())]
    content_ids[original] = None
    posts["content_id"] = content_ids

    # Campaign attribution: while a firm campaign is live, ~50% of posts join it
    camp_ids = np.full(n, None, dtype=object)
    created_dates = posts.created_at.dt.normalize().values
    for a, g in camp_by_firm.items():
        in_firm = acct == a
        for c in g.itertuples():
            live = (in_firm & (camp_ids == None)  # noqa: E711
                    & (created_dates >= np.datetime64(c.start_date))
                    & (created_dates <= np.datetime64(c.end_date)))
            camp_ids[live & (rng.random(n) < 0.5)] = c.campaign_id
    posts["campaign_id"] = camp_ids

    # ---------------- Compliance reviews ----------------
    pre_approved = posts.content_id.map(content.set_index("content_id")["pre_approved"]).fillna(False).astype(bool)
    review_type = np.where(pre_approved, "auto", "manual")
    submitted = posts.created_at + pd.to_timedelta(rng.integers(30, 900, n), "s")

    # Manual turnaround: lognormal hours, firm speed factor, slight improvement over time,
    # weekend submissions wait longer
    months_in = ((posts.created_at.dt.year - WINDOW_START.year) * 12
                 + posts.created_at.dt.month - WINDOW_START.month).values
    speed = posts.account_id.map(firm_review_speed).values
    base_hrs = rng.lognormal(mean=1.6, sigma=0.8, size=n) * speed * (1 - 0.008 * months_in)
    weekend = submitted.dt.dayofweek.values >= 5
    base_hrs = base_hrs + np.where(weekend, rng.uniform(24, 60, n), 0)
    turnaround = np.where(review_type == "auto", rng.uniform(0.001, 0.02, n), base_hrs)
    reviewed = submitted + pd.to_timedelta(turnaround, "h")

    decision = np.where(
        review_type == "auto", "approved",
        rng.choice(["approved", "rejected", "returned_for_edits"], n, p=[0.82, 0.08, 0.10]))
    flag = np.where(decision == "approved", None,
                    rng.choice(FLAG_REASONS, n, p=[0.28, 0.17, 0.3, 0.15, 0.1]))
    reviewer = np.full(n, "system", dtype=object)
    for a, revs in reviewers.items():
        mask = (acct == a) & (review_type == "manual")
        reviewer[mask] = np.array(revs, dtype=object)[rng.integers(0, len(revs), mask.sum())]

    # Pending at extract time = no decision yet (late-arriving)
    cutoff = pd.Timestamp(EXTRACT_TS).tz_localize(None)  # timestamps are naive UTC
    pending = reviewed > cutoff
    reviews = pd.DataFrame({
        "review_id": uid("rvw", n, rng),
        "post_id": posts.post_id,
        "review_type": review_type,
        "submitted_at": submitted,
        "reviewed_at": reviewed.where(~pending),
        "decision": pd.Series(decision).where(~pending.values, None),
        "flag_reason": pd.Series(flag).where(~pending.values, None),
        "reviewer_id": pd.Series(reviewer).where(~pending.values, None),
    })

    # Publishing: approved posts publish shortly after review
    is_approved = (reviews.decision == "approved").values
    published = reviewed + pd.to_timedelta(rng.integers(60, 7200, n), "s")
    posts["status"] = np.select(
        [pending.values, is_approved, decision == "rejected"],
        ["pending_review", "published", "rejected"], "returned_for_edits")
    posts["published_at"] = published.where(is_approved)

    # ---------------- Post metrics (snapshot at extract time) ----------------
    pub = posts[posts.status == "published"]
    reach_mu = {"LinkedIn": 5.6, "Facebook": 5.1, "X": 4.6, "Instagram": 5.0}
    act = pub.advisor_id.map(advisors.set_index("advisor_id")["_activity"]).values
    impressions = np.round(
        rng.lognormal([reach_mu[c] for c in pub.channel], 0.7) * (0.7 + 0.3 * np.sqrt(act))
    ).astype(int)
    camp_boost = np.where(pub.campaign_id.notna(), 1.25, 1.0)
    # Content resonance: some themes engage far better than others, and
    # advisor-original posts (personal voice) engage best of all — the
    # trade-off being that they need manual compliance review.
    theme_lift = {
        "Retirement Planning": 1.30, "Market Volatility": 1.15, "Community & Events": 1.40,
        "Women & Wealth": 1.20, "Tax Season": 1.00, "Year-End Planning": 0.95,
        "Estate Planning": 0.85, "College Savings": 0.80, "Medicare & Health": 0.90,
        "Firm News": 0.60,
    }
    theme = pub.content_id.map(content.set_index("content_id")["theme"])
    lift = theme.map(theme_lift).fillna(1.55).values          # NaN theme = advisor-original
    eng_mult = camp_boost * lift
    ctr = np.clip(rng.beta(2, 120, len(pub)) * eng_mult, 0, 0.3)
    metrics = pd.DataFrame({
        "post_id": pub.post_id.values,
        "impressions": impressions,
        "clicks": rng.binomial(impressions, ctr),
        "reactions": rng.binomial(impressions, np.clip(rng.beta(2, 60, len(pub)) * eng_mult, 0, 1)),
        "comments": rng.binomial(impressions, np.clip(rng.beta(1, 600, len(pub)) * eng_mult, 0, 1)),
        "shares": rng.binomial(impressions, np.clip(rng.beta(1, 900, len(pub)) * eng_mult, 0, 1)),
        "captured_at": EXTRACT_TS.strftime("%Y-%m-%dT%H:%M:%SZ"),
    })
    return posts, reviews, metrics


def gen_messages(firms, advisors, rng):
    firm_traj = firms.set_index("account_id")["_trajectory"]
    texting = firms[firms.modules.str.contains("texting")].account_id
    adv = advisors[advisors.account_id.isin(texting) & advisors.platform_activated_date.notna()]
    frames = []
    for m_i, m in enumerate(month_starts(WINDOW_START, WINDOW_END)):
        m_end = m + timedelta(days=days_in_month(m) - 1)
        a = adv[(adv.platform_activated_date <= m_end)
                & (adv.departed_date.isna() | (adv.departed_date >= m))]
        traj = firm_traj.reindex(a.account_id).values
        engaged = rng.random(len(a)) < engaged_prob(a._activity.values, traj, m_i, a.platform_activated_date.values, m)
        counts = engaged * np.maximum(1, rng.poisson(a._activity.values * 2.2))
        idx = np.repeat(np.arange(len(a)), counts)
        k = len(idx)
        if k == 0:
            continue
        frames.append(pd.DataFrame({
            "advisor_id": a.advisor_id.values[idx],
            "sent_at": pd.Timestamp(m)
            + pd.to_timedelta(rng.integers(0, days_in_month(m) * 86400, k), "s"),
            "direction": rng.choice(["outbound", "inbound"], k, p=[0.6, 0.4]),
            "flagged_by_lexicon": rng.random(k) < 0.018,
        }))
    msgs = pd.concat(frames, ignore_index=True)
    msgs.insert(0, "message_id", uid("msg", len(msgs), rng))
    return msgs


def gen_leads(posts, advisors, rng):
    pub = posts[posts.status == "published"]
    # ~1 lead per 40 published posts, biased to active advisors
    k = len(pub) // 40
    pick = pub.sample(k, random_state=int(rng.integers(0, 1e9)))
    src = np.where(rng.random(k) < 0.75, pick.channel.values,
                   rng.choice(LEAD_SOURCES, k))
    created = pd.to_datetime(pick.published_at) + pd.to_timedelta(
        rng.integers(3600, 14 * 86400, k), "s")
    meeting = rng.random(k) < 0.32
    client = meeting & (rng.random(k) < 0.35)
    leads = pd.DataFrame({
        "lead_id": uid("led", k, rng),
        "advisor_id": pick.advisor_id.values,
        "source_channel": src,
        "created_at": created.values,
        "meeting_booked": meeting,
        "became_client": client,
    })
    return leads[leads.created_at <= pd.Timestamp(EXTRACT_TS).tz_localize(None)]


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def main(out: Path, seed: int) -> None:
    rng = np.random.default_rng(seed)
    fake = Faker("en_US")
    Faker.seed(seed)

    firms, contracts = gen_firms(rng)
    advisors = gen_advisors(firms, contracts, rng, fake)
    campaigns = gen_campaigns(firms, rng)
    content = gen_content(firms, rng)
    posts, reviews, metrics = gen_posts_and_reviews(firms, advisors, campaigns, content, rng)
    messages = gen_messages(firms, advisors, rng)
    leads = gen_leads(posts, advisors, rng)

    # ---- Messiness ----
    posts["channel"] = messy_case(posts["channel"], rng)
    dupes = posts.sample(frac=0.006, random_state=seed)          # re-sent export batch
    posts = pd.concat([posts, dupes], ignore_index=True)

    # ---- Render timestamps like the source systems would ----
    posts["created_at"] = mixed_ts(posts.created_at, rng)
    posts["published_at"] = mixed_ts(posts.published_at, rng)
    reviews["submitted_at"] = mixed_ts(reviews.submitted_at, rng, eastern_share=0.5)
    reviews["reviewed_at"] = mixed_ts(reviews.reviewed_at, rng, eastern_share=0.5)
    messages["sent_at"] = mixed_ts(messages.sent_at, rng, eastern_share=0.0)
    leads["created_at"] = mixed_ts(leads.created_at, rng, eastern_share=0.0)
    content["created_at"] = mixed_ts(content.created_at, rng, eastern_share=0.0)

    tables = {
        "crm/accounts": firms.drop(columns="_trajectory"),
        "crm/contract_changes": contracts,
        "platform/advisors": advisors.drop(columns="_activity"),
        "platform/campaigns": campaigns,
        "platform/content_library": content,
        "platform/posts": posts.drop(columns="account_id"),
        "platform/post_metrics": metrics,
        "platform/client_messages": messages,
        "platform/leads": leads,
        "compliance/review_events": reviews,
    }
    for name, df in tables.items():
        path = out / f"{name}.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(path, index=False)
        print(f"  {name:<28} {len(df):>9,} rows")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    p.add_argument("--out", type=Path, default=Path("data/raw"))
    p.add_argument("--seed", type=int, default=42)
    a = p.parse_args()
    print(f"Generating Quillmark source data (seed={a.seed}) -> {a.out}/")
    main(a.out, a.seed)
