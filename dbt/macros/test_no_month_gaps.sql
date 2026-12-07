{# Falha se existir algum mês faltando na sequência da coluna (tipo DATE no 1º dia do mês). #}
{% test no_month_gaps(model, column_name) %}
with months as (
    select {{ column_name }} as m, lag({{ column_name }}) over (order by {{ column_name }}) as prev_m
    from {{ model }}
)
select *
from months
where prev_m is not null and m <> prev_m + interval 1 month
{% endtest %}
