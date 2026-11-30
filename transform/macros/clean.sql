{# Parse an ISO-8601 string with any UTC offset ("Z", "-05:00") into a UTC timestamp.
   Dispatched per warehouse: the syntax differs, the result is the same. #}
{% macro to_utc(column) -%}
    {{ return(adapter.dispatch('to_utc')(column)) }}
{%- endmacro %}

{% macro default__to_utc(column) -%}
    (cast({{ column }} as timestamptz) at time zone 'UTC')
{%- endmacro %}

{% macro snowflake__to_utc(column) -%}
    convert_timezone('UTC', try_to_timestamp_tz({{ column }}))::timestamp_ntz
{%- endmacro %}

{% macro bigquery__to_utc(column) -%}
    datetime(timestamp({{ column }}), 'UTC')
{%- endmacro %}

{# Trim whitespace and collapse casing drift onto a canonical list of values. #}
{% macro standardise(column, canonical_values) -%}
    case lower(trim({{ column }}))
    {%- for v in canonical_values %}
        when '{{ v | lower }}' then '{{ v }}'
    {%- endfor %}
        else trim({{ column }})
    end
{%- endmacro %}
