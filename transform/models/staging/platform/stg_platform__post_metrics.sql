with source as (
    select * from {{ source('raw', 'platform__post_metrics') }}
)

select
    post_id,
    cast(impressions as integer)                     as impressions,
    cast(clicks as integer)                          as clicks,
    cast(reactions as integer)                       as reactions,
    cast(comments as integer)                        as comments,
    cast(shares as integer)                          as shares,
    {{ to_utc('captured_at') }}                      as captured_at
from source
