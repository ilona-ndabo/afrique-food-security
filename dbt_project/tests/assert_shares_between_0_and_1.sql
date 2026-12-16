{{ config(severity='warn') }}

-- Avertissement (non bloquant) : proportions en dehors de 0 à 1.
-- Cas connu : SEN-2021, part de population analysée à 1.01 (arrondi dans la source).

select entity_year_key, phase3plus_share, share_population_analysed
from {{ ref('fct_food_insecurity_africa') }}
where phase3plus_share < 0 or phase3plus_share > 1
   or share_population_analysed < 0 or share_population_analysed > 1
