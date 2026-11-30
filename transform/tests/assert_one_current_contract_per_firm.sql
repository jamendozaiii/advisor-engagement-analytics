-- SCD Type 2 integrity: every firm has exactly one current contract version.
select firm_id, count(*) filter (where is_current) as current_versions
from {{ ref('dim_firm_contracts') }}
group by firm_id
having count(*) filter (where is_current) <> 1
