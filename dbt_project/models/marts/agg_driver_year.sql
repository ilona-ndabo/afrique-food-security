-- Facteur principal de crise par année : nombre de pays concernés et population en phase 3 ou plus.
-- Les groupes "réfugiés" sont exclus pour éviter les doubles comptages.

select
    primary_driver,
    primary_driver_fr,
    year_of_reference,
    count(distinct iso3)         as n_countries,
    sum(phase3plus_n)            as phase3plus_n
from {{ ref('fct_food_insecurity_africa') }}
where not is_refugee_entity
  and primary_driver is not null
group by 1, 2, 3
order by year_of_reference, primary_driver
