with source as (
    select * from {{ source('raw', 'platform__campaigns') }}
)

select
    campaign_id,
    account_id                                       as firm_id,
    trim(campaign_name)                              as campaign_name,
    trim(theme)                                      as theme,
    cast(start_date as date)                         as start_date,
    cast(end_date as date)                           as end_date
from source
