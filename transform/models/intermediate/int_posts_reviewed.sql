{#
  Joins each post to its compliance review and engagement snapshot, and
  derives the review measures every compliance metric is built on.
#}
with posts as (
    select * from {{ ref('stg_platform__posts') }}
),

reviews as (
    select * from {{ ref('stg_compliance__review_events') }}
),

metrics as (
    select * from {{ ref('stg_platform__post_metrics') }}
),

content as (
    select content_id, content_source, theme from {{ ref('stg_platform__content_library') }}
)

select
    p.post_id,
    p.advisor_id,
    p.content_id,
    p.campaign_id,
    p.channel,
    p.status,
    coalesce(c.content_source, 'Advisor-original')        as content_source,
    c.theme                                               as content_theme,
    p.created_at,
    p.published_at,

    r.review_id,
    r.review_type,
    r.decision,
    r.flag_reason,
    r.reviewer_id,
    r.is_pending,
    r.submitted_at,
    r.reviewed_at,
    {{ dbt.datediff('r.submitted_at', 'r.reviewed_at', 'second') }} / 3600.0 as review_turnaround_hours,
    case
        when r.review_type = 'manual' and not r.is_pending
        then {{ dbt.datediff('r.submitted_at', 'r.reviewed_at', 'second') }} / 3600.0 <= {{ var('review_sla_hours') }}
    end                                                   as is_within_sla,

    coalesce(m.impressions, 0)                            as impressions,
    coalesce(m.clicks, 0)                                 as clicks,
    coalesce(m.reactions, 0)                              as reactions,
    coalesce(m.comments, 0)                               as comments,
    coalesce(m.shares, 0)                                 as shares
from posts p
left join reviews r on r.post_id = p.post_id
left join metrics m on m.post_id = p.post_id
left join content c on c.content_id = p.content_id
