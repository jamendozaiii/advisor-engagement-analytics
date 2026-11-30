with source as (
    select * from {{ source('raw', 'platform__leads') }}
)

select
    lead_id,
    advisor_id,
    {{ standardise('source_channel', ['LinkedIn', 'Facebook', 'X', 'Instagram', 'Advisor Website', 'Text Message', 'Referral']) }} as source_channel,
    {{ to_utc('created_at') }}                       as created_at,
    cast(meeting_booked as boolean)                  as meeting_booked,
    cast(became_client as boolean)                   as became_client
from source
