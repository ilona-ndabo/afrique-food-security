-- Une ligne par pays africain (ou groupe "réfugiés") et par année de référence.
-- Table principale lue par l'application Streamlit.

select
    s.entity_key,
    s.entity_year_key,
    s.iso3,
    s.country_name_en,
    s.country_name_fr,
    s.is_refugee_entity,
    s.sub_region,
    s.year_of_reference,
    s.grfc_edition,
    s.is_selected_in_grfc,
    s.data_status,
    s.is_data_available,
    s.methodology,
    s.is_data_gap,
    s.analysis_period,

    s.total_population,
    s.population_analysed,
    s.share_population_analysed,

    s.phase3plus_n,
    s.phase3plus_share,
    s.phase3plus_lower_n,
    s.phase3plus_lower_share,
    s.phase3plus_share is not null                          as has_phase3plus_estimate,

    s.phase1_share,
    s.phase2_share,
    s.phase3_share,
    s.phase4_share,
    s.phase5_share,
    s.is_phase1_2_merged,

    s.primary_driver,
    d1.driver_fr                                            as primary_driver_fr,
    s.secondary_driver,
    d2.driver_fr                                            as secondary_driver_fr,
    s.tertiary_driver

from {{ ref('stg_grfc_afi') }} s
left join {{ ref('driver_labels') }} d1 on s.primary_driver = d1.driver_en
left join {{ ref('driver_labels') }} d2 on s.secondary_driver = d2.driver_en
where s.is_africa
