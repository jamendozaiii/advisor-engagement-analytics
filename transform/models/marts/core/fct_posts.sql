{#
  Grain: one row per post submitted by a client-firm advisor.
  Combines the post, its compliance review and its engagement snapshot.

  Incremental: after the first full build, each run only reprocesses posts
  created within the lookback window and merges them on post_id. The
  lookback exists because facts arrive late: a post submitted on Friday may
  not be reviewed or published until Monday, and its engagement keeps
  growing. Rows inside the window are updated in place; older rows are
  left alone. A full refresh (`dbt build --full-refresh`) rebuilds history.
#}
{{
    config(
        materialized = 'incremental',
        unique_key = 'post_id',
        incremental_strategy = 'delete+insert',
        on_schema_change = 'fail'
    )
}}

{% set lookback_days = 14 %}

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
{% if is_incremental() %}
where p.created_at >= (
    select {{ dbt.dateadd('day', -lookback_days, 'max(created_at)') }} from {{ this }}
)
{% endif %}
