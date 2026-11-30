{#
  THE governed metrics table. One row per client firm per month.
  Every dashboard reads from here; every metric is defined once, below,
  exactly as written in docs/metric-dictionary.md.

  Design rule: store additive counts (numerators and denominators) alongside
  each ratio. Ratios must never be averaged across months or firms —
  re-aggregate the counts, then divide. (Averaging ratios is one of the most
  common ways dashboards end up disagreeing with each other.)
#}
with seats as (
    select firm_id, month_start, contracted_seats
    from {{ ref('fct_firm_monthly_seats') }}
),

adoption as (
    select
        firm_id,
        month_start,
        count(*)                                        as roster_advisors,
        count(*) filter (where is_activated)            as activated_advisors,
        count(*) filter (where is_active)               as active_advisors
    from {{ ref('fct_advisor_monthly_activity') }}
    group by all
),

content as (   -- by month published
    select
        firm_id,
        cast(date_trunc('month', published_at) as date) as month_start,
        count(*)                                        as posts_published,
        count(*) filter (where content_source <> 'Advisor-original') as library_posts_published,
        count(*) filter (where is_campaign_post)        as campaign_posts_published,
        sum(impressions)                                as impressions,
        sum(clicks)                                     as clicks,
        sum(reactions + comments + shares)              as engagements
    from {{ ref('fct_posts') }}
    where published_at is not null
    group by all
),

compliance as (   -- by month decided
    select
        firm_id,
        cast(date_trunc('month', reviewed_at) as date)  as month_start,
        count(*)                                        as reviews_decided,
        count(*) filter (where review_type = 'auto')    as auto_approvals,
        count(*) filter (where review_type = 'manual')  as manual_reviews,
        count(*) filter (where is_within_sla)           as manual_reviews_within_sla,
        count(*) filter (where review_type = 'manual' and review_decision = 'rejected')           as manual_rejections,
        count(*) filter (where review_type = 'manual' and review_decision = 'returned_for_edits') as manual_returns,
        median(review_turnaround_hours) filter (where review_type = 'manual')                     as median_manual_turnaround_hours
    from {{ ref('fct_posts') }}
    where reviewed_at is not null
    group by all
),

messages as (
    select
        a.firm_id,
        cast(date_trunc('month', m.sent_at) as date)    as month_start,
        count(*)                                        as client_messages,
        count(*) filter (where m.is_flagged)            as client_messages_flagged
    from {{ ref('stg_platform__client_messages') }} m
    inner join {{ ref('dim_advisors') }} a on a.advisor_id = m.advisor_id
    group by all
),

outcomes as (
    select
        a.firm_id,
        cast(date_trunc('month', l.created_at) as date) as month_start,
        count(*)                                        as leads,
        count(*) filter (where l.meeting_booked)        as meetings_booked,
        count(*) filter (where l.became_client)         as new_clients
    from {{ ref('stg_platform__leads') }} l
    inner join {{ ref('dim_advisors') }} a on a.advisor_id = l.advisor_id
    group by all
)

select
    s.firm_id,
    s.month_start,

    -- Adoption ------------------------------------------------------------
    s.contracted_seats,
    coalesce(ad.roster_advisors, 0)                     as roster_advisors,
    coalesce(ad.activated_advisors, 0)                  as activated_advisors,
    coalesce(ad.active_advisors, 0)                     as active_advisors,
    ad.activated_advisors / nullif(ad.roster_advisors, 0)     as activation_rate,
    ad.active_advisors    / nullif(ad.activated_advisors, 0)  as active_rate,
    ad.active_advisors    / nullif(s.contracted_seats, 0)     as seat_utilisation,

    -- Content & presence ----------------------------------------------------
    coalesce(c.posts_published, 0)                      as posts_published,
    coalesce(c.library_posts_published, 0)              as library_posts_published,
    coalesce(c.campaign_posts_published, 0)             as campaign_posts_published,
    coalesce(c.impressions, 0)                          as impressions,
    coalesce(c.clicks, 0)                               as clicks,
    coalesce(c.engagements, 0)                          as engagements,
    c.posts_published / nullif(ad.active_advisors, 0)   as posts_per_active_advisor,
    c.engagements     / nullif(c.impressions, 0)        as engagement_rate,
    c.clicks          / nullif(c.impressions, 0)        as click_through_rate,
    c.library_posts_published / nullif(c.posts_published, 0) as library_share,

    -- Compliance ------------------------------------------------------------
    coalesce(cp.reviews_decided, 0)                     as reviews_decided,
    coalesce(cp.auto_approvals, 0)                      as auto_approvals,
    coalesce(cp.manual_reviews, 0)                      as manual_reviews,
    coalesce(cp.manual_reviews_within_sla, 0)           as manual_reviews_within_sla,
    coalesce(cp.manual_rejections, 0)                   as manual_rejections,
    coalesce(cp.manual_returns, 0)                      as manual_returns,
    cp.median_manual_turnaround_hours,                  -- not additive: recompute from fct_posts for longer periods
    cp.auto_approvals            / nullif(cp.reviews_decided, 0) as auto_approval_share,
    cp.manual_reviews_within_sla / nullif(cp.manual_reviews, 0)  as within_sla_rate,
    cp.manual_rejections         / nullif(cp.manual_reviews, 0)  as rejection_rate,
    cp.manual_returns            / nullif(cp.manual_reviews, 0)  as returned_for_edits_rate,
    coalesce(msg.client_messages, 0)                    as client_messages,
    coalesce(msg.client_messages_flagged, 0)            as client_messages_flagged,
    msg.client_messages_flagged / nullif(msg.client_messages, 0) as messages_flagged_rate,

    -- Outcomes --------------------------------------------------------------
    coalesce(o.leads, 0)                                as leads,
    coalesce(o.meetings_booked, 0)                      as meetings_booked,
    coalesce(o.new_clients, 0)                          as new_clients,
    o.new_clients / nullif(o.leads, 0)                  as lead_to_client_rate

from seats s
left join adoption ad  using (firm_id, month_start)
left join content c    using (firm_id, month_start)
left join compliance cp using (firm_id, month_start)
left join messages msg using (firm_id, month_start)
left join outcomes o   using (firm_id, month_start)
