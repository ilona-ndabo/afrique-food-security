-- Population en phase 3 ou plus, agrégée par sous-région et par année.
-- Seuls les pays ayant une estimation sont comptés ; les groupes "réfugiés" sont exclus
-- pour éviter les doubles comptages.

with base as (

    select *
    from {{ ref('fct_food_insecurity_africa') }}
    where not is_refugee_entity
      and has_phase3plus_estimate
      and phase3plus_n is not null
      and population_analysed > 0

),

par_region as (

    select
        sub_region,
        year_of_reference,
        count(distinct iso3)                                          as n_countries_with_data,
        sum(phase3plus_n)                                             as phase3plus_n,
        sum(population_analysed)                                      as population_analysed,
        sum(phase3plus_n) * 1.0 / nullif(sum(population_analysed), 0) as phase3plus_share
    from base
    group by 1, 2

),

afrique as (

    select
        'Africa (total)'                                              as sub_region,
        year_of_reference,
        count(distinct iso3)                                          as n_countries_with_data,
        sum(phase3plus_n)                                             as phase3plus_n,
        sum(population_analysed)                                      as population_analysed,
        sum(phase3plus_n) * 1.0 / nullif(sum(population_analysed), 0) as phase3plus_share
    from base
    group by 1, 2

)

select * from par_region
union all
select * from afrique
order by sub_region, year_of_reference
