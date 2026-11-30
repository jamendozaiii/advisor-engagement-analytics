with source as (
    select * from {{ source('raw', 'platform__content_library') }}
)

select
    content_id,
    account_id                                       as firm_id,   -- null = shared third-party library
    trim(title)                                      as title,
    trim(theme)                                      as theme,
    trim(source)                                     as content_source,
    cast(pre_approved as boolean)                    as is_pre_approved,
    {{ to_utc('created_at') }}                       as created_at
from source
