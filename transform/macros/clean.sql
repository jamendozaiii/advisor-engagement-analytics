{# Parse an ISO-8601 string with any UTC offset ("Z", "-05:00") into a UTC timestamp. #}
{% macro to_utc(column) -%}
    (cast({{ column }} as timestamptz) at time zone 'UTC')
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
