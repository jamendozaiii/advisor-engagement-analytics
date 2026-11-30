select
    a.advisor_id,
    a.firm_id,
    a.advisor_name,
    a.role,
    a.region,
    a.hired_date,
    a.activated_date,
    a.departed_date,
    a.activated_date is not null                       as has_activated,
    {{ dbt.datediff('greatest(a.hired_date, f.contract_start_date)', 'a.activated_date', 'day') }}
                                                       as days_to_activate
from {{ ref('stg_platform__advisors') }} a
inner join {{ ref('dim_firms') }} f on f.firm_id = a.firm_id   -- drops internal accounts
