{#
  Grain: one row per post submitted by a client-firm advisor.
  Combines the post, its compliance review and its engagement snapshot.
#}
select
    p.post_id,
    p.advisor_id,
    a.firm_id,
    p.content_id,
    p.campaign_id,
    p.channel,
    p.status,
    p.content_source,
    p.content_theme,
    p.campaign_id is not null                          as is_campaign_post,

    p.created_at,
    cast(p.created_at as date)                         as created_date,
    p.published_at,

    p.review_type,
    p.decision                                         as review_decision,
    p.flag_reason,
    p.reviewer_id,
    p.is_pending                                       as is_review_pending,
    p.submitted_at,
    p.reviewed_at,
    p.review_turnaround_hours,
    p.is_within_sla,

    p.impressions,
    p.clicks,
    p.reactions,
    p.comments,
    p.shares
from {{ ref('int_posts_reviewed') }} p
inner join {{ ref('dim_advisors') }} a on a.advisor_id = p.advisor_id
