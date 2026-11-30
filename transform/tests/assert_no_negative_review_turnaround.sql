-- A review can't be decided before it was submitted. Catches timezone bugs:
-- if offsets weren't normalised to UTC, some turnarounds would go negative.
select post_id, submitted_at, reviewed_at, review_turnaround_hours
from {{ ref('fct_posts') }}
where review_turnaround_hours < 0
