{# Composição de taxas percentuais: (prod(1 + r/100) - 1) * 100, via soma de logaritmos.
   `where` opcional vira um FILTER do agregado. #}
{% macro compound_pct(column, where=none) -%}
    (exp(sum(ln(1 + {{ column }} / 100)){% if where %} filter (where {{ where }}){% endif %}) - 1) * 100
{%- endmacro %}
