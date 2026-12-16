-- Erreur bloquante : le nombre de personnes en phase 3 ou plus ne peut pas dépasser la population analysée.

select entity_year_key, phase3plus_n, population_analysed
from {{ ref('fct_food_insecurity_africa') }}
where phase3plus_n > population_analysed
