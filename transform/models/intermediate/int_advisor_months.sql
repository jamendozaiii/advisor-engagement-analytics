{#
  One row per advisor per month they were on a firm's roster.
  This grain powers every adoption metric (activated, active, seat utilisation).

  Note: generate_series is DuckDB/Postgres syntax. On Snowflake this would be
  a date-spine model (e.g. dbt_utils.date_spine) — the only adapter-specific
  line in the project.
#}
with months as (
    select cast(month_start as date) as month_start
    from generate_series(
        date '{{ var("window_start") }}',
        date '{{ var("window_end") }}',
        interval 1 month
    ) as t(month_start)
),

advisors as (
    select * from {{ ref('stg_platform__advisors') }}
),

roster as (
    select
        a.advisor_id,
        a.firm_id,
        m.month_start,
        last_day(m.month_start)                                     as month_end,
        a.activated_date is not null
            and a.activated_date <= last_day(m.month_start)         as is_activated
    from advisors a
    inner join {{ ref('stg_crm__accounts') }} f on f.firm_id = a.firm_id
    cross join months m
    where m.month_start >= date_trunc('month', f.contract_start_date)   -- only once the firm is a client
      and (a.departed_date is null or a.departed_date >= m.month_start)
),

posts as (
    select
        advisor_id,
        cast(date_trunc('month', created_at) as date)               as month_start,
        count(*)                                                    as posts_submitted,
        count(published_at)                                         as posts_published
    from {{ ref('stg_platform__posts') }}
    group by all
),

messages as (
    select
        advisor_id,
        cast(date_trunc('month', sent_at) as date)                  as month_start,
        count(*) filter (where direction = 'outbound')              as messages_sent
    from {{ ref('stg_platform__client_messages') }}
    group by all
)

select
    r.advisor_id,
    r.firm_id,
    r.month_start,
    r.is_activated,
    coalesce(p.posts_submitted, 0)                                  as posts_submitted,
    coalesce(p.posts_published, 0)                                  as posts_published,
    coalesce(msg.messages_sent, 0)                                  as messages_sent,
    r.is_activated
        and (coalesce(p.posts_submitted, 0) > 0
             or coalesce(msg.messages_sent, 0) > 0)                 as is_active
from roster r
left join posts p    on p.advisor_id = r.advisor_id and p.month_start = r.month_start
left join messages msg on msg.advisor_id = r.advisor_id and msg.month_start = r.month_start
