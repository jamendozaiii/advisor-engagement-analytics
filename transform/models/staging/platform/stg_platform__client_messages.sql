with source as (
    select * from {{ source('raw', 'platform__client_messages') }}
)

select
    message_id,
    advisor_id,
    {{ to_utc('sent_at') }}                          as sent_at,
    trim(direction)                                  as direction,
    cast(flagged_by_lexicon as boolean)              as is_flagged
from source
