with source as (
    select * from {{ source('raw', 'platform__advisors') }}
)

select
    advisor_id,
    account_id                                       as firm_id,
    trim(full_name)                                  as advisor_name,
    trim(role)                                       as role,
    coalesce(nullif(trim(region), ''), 'Unknown')    as region,
    cast(hired_date as date)                         as hired_date,
    cast(platform_activated_date as date)            as activated_date,
    cast(departed_date as date)                      as departed_date
from source
