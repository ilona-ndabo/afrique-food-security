with source as (

    select * from {{ source('raw', 'grfc_afi') }}

),

names as (

    select * from {{ ref('country_names') }}

),

cleaned as (

    select
        -- identifiants
        trim(s.iso3)                                              as iso3,
        trim(s.country_raw)                                       as country_name_raw,
        coalesce(n.country_name_en, trim(s.country_raw))          as country_name_en,
        coalesce(n.country_name_fr, trim(s.country_raw))          as country_name_fr,
        lower(s.country_raw) like '%refugee%'                     as is_refugee_entity,

        -- zone géographique
        trim(s.region)                                            as region_code,
        case trim(s.region)
            when 'WEST AFRICA' then 'West Africa'
            when 'EAST AFRICA' then 'East Africa'
            when 'CS AFRICA'   then 'Central & Southern Africa'
            when 'MENA'        then 'Middle East & North Africa'
            when 'ASIA'        then 'Asia'
            when 'LAC'         then 'Latin America & Caribbean'
            when 'EU'          then 'Europe'
        end                                                       as sub_region,
        trim(s.region) in ('WEST AFRICA', 'EAST AFRICA', 'CS AFRICA') as is_africa,

        -- édition et périmètre
        trim(s.grfc_edition)                                      as grfc_edition,
        cast(s.year_of_reference as integer)                      as year_of_reference,
        (trim(s.selected_in_grfc) = 'Y')                          as is_selected_in_grfc,
        {{ clean_text('s.selection_criteria') }}                  as selection_criteria,
        {{ clean_text('s.population_group_selected') }}           as population_group_selected,
        case trim(s.data_available)
            when 'Y' then true
            when 'N' then false
        end                                                       as is_data_available,
        case
            when trim(s.data_available) = 'Y' then 'Disponible'
            when trim(s.data_available) = 'N' then 'Indisponible'
            else 'Hors périmètre GRFC'
        end                                                       as data_status,

        -- méthode
        {{ clean_text('s.source') }}                              as source,
        {{ clean_text('s.population_group_analysed') }}           as population_group_analysed,
        {{ clean_text('s.methodology') }}                         as methodology,
        coalesce(trim(s.methodology) = 'Data gap', false)         as is_data_gap,
        {{ clean_text('s.analysis_period') }}                     as analysis_period,

        -- populations
        {{ clean_bigint('s.total_population') }}                  as total_population,
        {{ clean_bigint('s.population_analysed') }}               as population_analysed,
        {{ clean_double('s.pct_population_analysed') }}           as share_population_analysed,

        -- phase 3 ou plus (crise ou pire)
        {{ clean_bigint('s.phase3plus_n') }}                      as phase3plus_n,
        {{ clean_double('s.phase3plus_pct') }}                    as phase3plus_share,
        {{ clean_bigint('s.phase3plus_lower_n') }}                as phase3plus_lower_n,
        {{ clean_double('s.phase3plus_lower_pct') }}              as phase3plus_lower_share,

        -- répartition par phase (phases 1 et 2 souvent fusionnées dans la source)
        {{ clean_bigint('s.phase1_n') }}                          as phase1_n,
        {{ clean_double('s.phase1_pct') }}                        as phase1_share,
        {{ clean_bigint('s.phase2_n') }}                          as phase2_n,
        {{ clean_double('s.phase2_pct') }}                        as phase2_share,
        {{ clean_bigint('s.phase3_n') }}                          as phase3_n,
        {{ clean_double('s.phase3_pct') }}                        as phase3_share,
        {{ clean_bigint('s.phase4_n') }}                          as phase4_n,
        {{ clean_double('s.phase4_pct') }}                        as phase4_share,
        {{ clean_bigint('s.phase5_n') }}                          as phase5_n,
        {{ clean_double('s.phase5_pct') }}                        as phase5_share,
        lower(coalesce(s.phase1_pct, '')) like '%merged%'
            or lower(coalesce(s.phase1_n, '')) like '%merged%'    as is_phase1_2_merged,

        -- facteurs de crise
        {{ clean_driver('s.primary_driver') }}                    as primary_driver,
        {{ clean_driver('s.secondary_driver') }}                  as secondary_driver,
        {{ clean_driver('s.tertiary_driver') }}                   as tertiary_driver,

        -- traçabilité
        s._source_file                                            as source_file,
        cast(s._ingested_at as timestamp)                         as ingested_at

    from source s
    left join names n
        on trim(s.iso3) = n.iso3

),

-- Certaines lignes décrivent un groupe plutôt qu'un pays entier, avec le même code ISO3 :
-- "Congo - refugees", "Colombia - migrants", "Palestine - Gaza Strip"...
-- Le suffixe après " - " sert à distinguer ces entités dans la clé.
keyed as (

    select
        *,
        iso3 || case
            when country_name_raw like '% - %'
                then '-' || upper(regexp_replace(split_part(country_name_raw, ' - ', 2), '[^A-Za-z0-9]+', '', 'g'))
            else ''
        end as entity_key
    from cleaned

)

select
    entity_key,
    entity_key || '-' || year_of_reference as entity_year_key,
    * exclude (entity_key)
from keyed
