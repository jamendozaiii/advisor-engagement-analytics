with source as (
    select * from {{ source('raw', 'crm__contract_changes') }}
)

select
    md5(account_id || '|' || changed_at)             as contract_change_id,
    account_id                                       as firm_id,
    {{ to_utc('changed_at') }}                       as changed_at,
    trim(tier)                                       as tier,
    cast(contracted_seats as integer)                as contracted_seats,
    cast(next_renewal_date as date)                  as next_renewal_date,
    trim(change_reason)                              as change_reason
from source
