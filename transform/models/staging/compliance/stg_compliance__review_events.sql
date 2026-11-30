{#
  Review timestamps arrive from two services: some in UTC ("Z"), some with a
  US/Eastern offset. Both are normalised to UTC before turnaround is computed —
  skipping this step would skew turnaround by 4-5 hours for half the rows.
#}
with source as (
    select * from {{ source('raw', 'compliance__review_events') }}
)

select
    review_id,
    post_id,
    trim(review_type)                                as review_type,
    {{ to_utc('submitted_at') }}                     as submitted_at,
    {{ to_utc('reviewed_at') }}                      as reviewed_at,
    coalesce(trim(decision), 'pending')              as decision,
    trim(flag_reason)                                as flag_reason,
    reviewer_id,
    reviewed_at is null                              as is_pending
from source
