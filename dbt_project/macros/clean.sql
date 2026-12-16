{# Nombre décimal : retire les espaces ; tout texte non numérique ("-", "N/A", "merged with Phase 2"...) devient NULL #}
{% macro clean_double(col) -%}
    try_cast(trim({{ col }}) as double)
{%- endmacro %}

{# Entier (effectifs de population) #}
{% macro clean_bigint(col) -%}
    try_cast(round(try_cast(trim({{ col }}) as double)) as bigint)
{%- endmacro %}

{# Texte : retire les espaces ; "", "-" et "0" deviennent NULL #}
{% macro clean_text(col) -%}
    nullif(nullif(nullif(trim({{ col }}), ''), '-'), '0')
{%- endmacro %}

{# Facteurs de crise : une seule graphie par facteur ("Conflict/Insecurity" -> "Conflict/insecurity") #}
{% macro clean_driver(col) -%}
    case
        when {{ col }} is null then null
        when lower(trim({{ col }})) in ('', '-', '0') then null
        when lower(trim({{ col }})) = 'conflict/insecurity' then 'Conflict/insecurity'
        when lower(trim({{ col }})) = 'weather extremes' then 'Weather extremes'
        when lower(trim({{ col }})) = 'economic shocks' then 'Economic shocks'
        when lower(trim({{ col }})) in ('crop pests', 'pests and diseases') then 'Pests and diseases'
        else 'Other'
    end
{%- endmacro %}
