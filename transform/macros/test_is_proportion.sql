{# Generic test: a rate must sit between 0 and 1 (nulls allowed — e.g. no denominator that month). #}
{% test is_proportion(model, column_name) %}
select {{ column_name }}
from {{ model }}
where {{ column_name }} < 0 or {{ column_name }} > 1
{% endtest %}
