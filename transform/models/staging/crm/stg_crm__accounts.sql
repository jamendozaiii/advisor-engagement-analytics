with source as (
    select * from {{ source('raw', 'crm__accounts') }}
)

select
    account_id                                       as firm_id,
    trim(account_name)                               as firm_name,
    trim(segment)                                    as segment,
    trim(hq_region)                                  as hq_region,
    cast(contract_start_date as date)                as contract_start_date,
    contains(modules, 'social')                      as has_social_module,
    contains(modules, 'sites')                       as has_sites_module,
    contains(modules, 'texting')                     as has_texting_module,
    account_id in (
        {%- for a in var('internal_account_ids') %}'{{ a }}'{{ "," if not loop.last }}{% endfor -%}
    )                                                as is_internal
from source
