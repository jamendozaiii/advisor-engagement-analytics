{#
  Calendar spines — the only warehouse-specific SQL in the project.
  Each macro returns a query with one column (month_start / date_day).
  Add an implementation here to support another warehouse; no model changes.
#}

{% macro month_spine(start_date, end_date) -%}
    {{ return(adapter.dispatch('month_spine')(start_date, end_date)) }}
{%- endmacro %}

{% macro default__month_spine(start_date, end_date) -%}
    select cast(month_start as date) as month_start
    from generate_series(date '{{ start_date }}', date '{{ end_date }}', interval 1 month) as t(month_start)
{%- endmacro %}

{% macro snowflake__month_spine(start_date, end_date) -%}
    select dateadd(month, row_number() over (order by seq4()) - 1, '{{ start_date }}'::date) as month_start
    from table(generator(rowcount => 1200))
    qualify month_start <= '{{ end_date }}'::date
{%- endmacro %}

{% macro bigquery__month_spine(start_date, end_date) -%}
    select month_start
    from unnest(generate_date_array(date '{{ start_date }}', date '{{ end_date }}', interval 1 month)) as month_start
{%- endmacro %}

{% macro day_spine(start_date, end_date) -%}
    {{ return(adapter.dispatch('day_spine')(start_date, end_date)) }}
{%- endmacro %}

{% macro default__day_spine(start_date, end_date) -%}
    select cast(d as date) as date_day
    from generate_series(date '{{ start_date }}', date '{{ end_date }}', interval 1 day) as t(d)
{%- endmacro %}

{% macro snowflake__day_spine(start_date, end_date) -%}
    select dateadd(day, row_number() over (order by seq4()) - 1, '{{ start_date }}'::date) as date_day
    from table(generator(rowcount => 10000))
    qualify date_day <= '{{ end_date }}'::date
{%- endmacro %}

{% macro bigquery__day_spine(start_date, end_date) -%}
    select date_day
    from unnest(generate_date_array(date '{{ start_date }}', date '{{ end_date }}', interval 1 day)) as date_day
{%- endmacro %}
