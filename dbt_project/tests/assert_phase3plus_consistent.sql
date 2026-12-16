{{ config(severity='warn') }}

-- Avertissement (non bloquant) : effectif et proportion en phase 3 ou plus incohérents entre eux.
-- On compare la proportion fournie à effectif / population analysée, avec 3 points de tolérance.
-- On signale aussi les lignes où l'un des deux est renseigné sans l'autre.
-- Cas connus (2 lignes) : ZMB-2016 et ZMB-2017, où la proportion est à 0 sans effectif correspondant.

select entity_year_key, population_analysed, phase3plus_n, phase3plus_share
from {{ ref('fct_food_insecurity_africa') }}
where (phase3plus_n is null) <> (phase3plus_share is null)
   or (
        phase3plus_n is not null
        and population_analysed > 0
        and abs(phase3plus_n * 1.0 / population_analysed - phase3plus_share) > 0.03
      )
