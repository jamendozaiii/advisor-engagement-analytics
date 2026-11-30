{#
  Grain: one row per advisor per month on the roster (client firms only).
  Joined to the contract version in effect that month, so seat utilisation
  uses the seats the firm was paying for at the time.
#}
with activity as (
    select m.*
    from {{ ref('int_advisor_months') }} m
    inner join {{ ref('dim_firms') }} f on f.firm_id = m.firm_id
)

select
    a.advisor_id,
    a.firm_id,
    a.month_start,
    a.is_activated,
    a.is_active,
    a.posts_submitted,
    a.posts_published,
    a.messages_sent,
    c.contract_version_id,
    c.tier                                             as contract_tier
from activity a
left join {{ ref('dim_firm_contracts') }} c
    on  c.firm_id = a.firm_id
    and last_day(a.month_start) >= c.valid_from
    and (c.valid_to is null or last_day(a.month_start) < c.valid_to)
