{#
  Grain: one row per firm per month — the contracted seats in effect at month end.
  The denominator for seat utilisation (active advisors ÷ contracted seats).
#}
with months as (
    select distinct month_start from {{ ref('int_advisor_months') }}
)

select
    f.firm_id,
    m.month_start,
    c.contract_version_id,
    c.tier,
    c.contracted_seats
from {{ ref('dim_firms') }} f
cross join months m
inner join {{ ref('dim_firm_contracts') }} c
    on  c.firm_id = f.firm_id
    and last_day(m.month_start) >= c.valid_from
    and (c.valid_to is null or last_day(m.month_start) < c.valid_to)
