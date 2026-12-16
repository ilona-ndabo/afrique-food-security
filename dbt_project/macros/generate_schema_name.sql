{#
  Par défaut dbt préfixe le schéma personnalisé par le schéma de la cible
  (ex. "main_staging"). On veut des noms propres : "staging", "marts", "reference".
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
