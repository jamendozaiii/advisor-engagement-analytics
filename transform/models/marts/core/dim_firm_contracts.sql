{#
  Slowly Changing Dimension (Type 2): one row per version of a firm's contract.
  Lets reports answer "how many seats did this firm pay for *at the time*?" —
  e.g. seat utilisation in Q1 2025 uses the Q1 2025 seat count, not today's.
#}
with changes as (
    select * from {{ ref('stg_crm__contract_changes') }}
    where firm_id not in (
        {%- for a in var('internal_account_ids') %}'{{ a }}'{{ "," if not loop.last }}{% endfor -%}
    )
)

select
    contract_change_id                                              as contract_version_id,
    firm_id,
    tier,
    contracted_seats,
    next_renewal_date,
    change_reason,
    cast(changed_at as date)                                        as valid_from,
    cast(lead(changed_at) over (partition by firm_id order by changed_at) as date)
                                                                    as valid_to,   -- exclusive; null = current
    lead(changed_at) over (partition by firm_id order by changed_at) is null
                                                                    as is_current,
    contracted_seats - lag(contracted_seats) over (partition by firm_id order by changed_at)
                                                                    as seat_change
from changes
