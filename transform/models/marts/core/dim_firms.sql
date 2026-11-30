{# Client firms with their current contract terms. Internal accounts excluded. #}
with firms as (
    select * from {{ ref('stg_crm__accounts') }}
    where not is_internal
),

current_contract as (
    select * from {{ ref('dim_firm_contracts') }}
    where is_current
)

select
    f.firm_id,
    f.firm_name,
    f.segment,
    f.hq_region,
    f.contract_start_date,
    f.has_social_module,
    f.has_sites_module,
    f.has_texting_module,
    c.tier                     as current_tier,
    c.contracted_seats         as current_contracted_seats,
    c.next_renewal_date
from firms f
left join current_contract c on c.firm_id = f.firm_id
