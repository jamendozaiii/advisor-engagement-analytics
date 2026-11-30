-- Business rule: nothing goes live without compliance approval.
-- Returns offending rows; the test passes when none are returned.
select post_id, status, review_decision
from {{ ref('fct_posts') }}
where status = 'published'
  and review_decision <> 'approved'
