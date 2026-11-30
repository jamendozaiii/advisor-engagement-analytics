select
    c.campaign_id,
    c.firm_id,
    c.campaign_name,
    c.theme,
    c.start_date,
    c.end_date,
    {{ dbt.datediff('c.start_date', 'c.end_date', 'day') }} + 1     as duration_days
from {{ ref('stg_platform__campaigns') }} c
inner join {{ ref('dim_firms') }} f on f.firm_id = c.firm_id
