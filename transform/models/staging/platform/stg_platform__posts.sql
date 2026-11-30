{#
  Two source problems are fixed here:
    1. Duplicate rows — a second export batch re-sent ~0.6% of posts.
       Rows are identical, so keep one per post_id.
    2. Channel casing / whitespace drift ("linkedin", "LINKEDIN ").
#}
with source as (
    select * from {{ source('raw', 'platform__posts') }}
),

deduplicated as (
    select *
    from source
    qualify row_number() over (partition by post_id order by _loaded_at) = 1
)

select
    post_id,
    advisor_id,
    content_id,
    campaign_id,
    {{ standardise('channel', ['LinkedIn', 'Facebook', 'X', 'Instagram']) }} as channel,
    trim(status)                                     as status,
    {{ to_utc('created_at') }}                       as created_at,
    {{ to_utc('published_at') }}                     as published_at
from deduplicated
