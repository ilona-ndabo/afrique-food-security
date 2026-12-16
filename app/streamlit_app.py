"""
Application Streamlit : insécurité alimentaire aiguë en Afrique (GRFC 2016-2025).

Lit les tables finales produites par dbt dans DuckDB :
    marts.fct_food_insecurity_africa   (pays x année)
    marts.agg_region_year              (sous-région x année)
    marts.agg_driver_year              (facteur de crise x année)

Lancer :  streamlit run app/streamlit_app.py
"""

import os
from pathlib import Path

import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

PROJECT_DIR = Path(__file__).resolve().parents[1]
DB_PATH = Path(os.environ.get("DUCKDB_PATH", PROJECT_DIR / "data" / "warehouse.duckdb"))

REGION_FR = {
    "West Africa": "Afrique de l'Ouest",
    "East Africa": "Afrique de l'Est",
    "Central & Southern Africa": "Afrique centrale et australe",
    "Africa (total)": "Afrique (total)",
}
PHASE_COLORS = {"Phase 3 (crise)": "#fdae61", "Phase 4 (urgence)": "#d7301f", "Phase 5 (catastrophe)": "#7f0000"}

st.set_page_config(page_title="Insécurité alimentaire en Afrique", page_icon="🌍", layout="wide")


# --------------------------------------------------------------------------- données
@st.cache_data(show_spinner=False, ttl=600)
def run_query(sql: str) -> pd.DataFrame:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        return con.execute(sql).df()
    finally:
        con.close()


if not DB_PATH.exists():
    st.error(f"Base de données introuvable : {DB_PATH}")
    st.info("Lancez d'abord le pipeline (DAG Airflow `grfc_food_security_pipeline`, ou voir le README).")
    st.stop()

try:
    fact = run_query("select * from marts.fct_food_insecurity_africa")
    region = run_query("select * from marts.agg_region_year")
    drivers = run_query("select * from marts.agg_driver_year")
except duckdb.Error as e:
    st.error("Les tables dbt sont absentes ou illisibles.")
    st.info("Lancez le pipeline pour les créer.")
    st.caption(f"Détail technique : {e}")
    st.stop()

fact["share_pct"] = fact["phase3plus_share"] * 100
fact["region_fr"] = fact["sub_region"].map(REGION_FR)
region["share_pct"] = region["phase3plus_share"] * 100
region["region_fr"] = region["sub_region"].map(REGION_FR)

# --------------------------------------------------------------------------- filtres
st.sidebar.header("Filtres")
all_regions = sorted(fact["sub_region"].unique())
sel_regions = st.sidebar.multiselect(
    "Sous-régions", all_regions, default=all_regions, format_func=lambda r: REGION_FR.get(r, r)
)
y_min, y_max = int(fact["year_of_reference"].min()), int(fact["year_of_reference"].max())
y_range = st.sidebar.slider("Période", y_min, y_max, (y_min, y_max))
incl_ref = st.sidebar.checkbox("Inclure le groupe « Congo - réfugiés »", value=False)
st.sidebar.caption(
    "Source : GRFC (Global Report on Food Crises), éditions 2017 à 2025. "
    "L'Afrique du Nord n'est pas couverte (classée MENA par le GRFC). L'année 2025 est partielle."
)

if not sel_regions:
    st.warning("Sélectionnez au moins une sous-région.")
    st.stop()

f = fact[
    fact["sub_region"].isin(sel_regions)
    & fact["year_of_reference"].between(*y_range)
]
if not incl_ref:
    f = f[~f["is_refugee_entity"]]
f_est = f[f["has_phase3plus_estimate"]]

years_in_range = sorted(f["year_of_reference"].unique())
y_end = y_range[1]

st.title("Insécurité alimentaire aiguë en Afrique")
st.caption(
    "Part de la population en phase 3 ou plus de l'IPC / Cadre Harmonisé (crise, urgence ou catastrophe), "
    f"par pays et par année, {y_range[0]} à {y_range[1]}."
)

tab_overview, tab_country, tab_drivers, tab_quality, tab_data = st.tabs(
    ["Vue d'ensemble", "Pays", "Facteurs de crise", "Qualité des données", "Données"]
)

# --------------------------------------------------------------------------- vue d'ensemble
with tab_overview:
    r_end = region[(region["sub_region"].isin(sel_regions)) & (region["year_of_reference"] == y_end)]
    n_pays = int(r_end["n_countries_with_data"].sum())
    n_pers = r_end["phase3plus_n"].sum()
    pop = r_end["population_analysed"].sum()
    part = (n_pers / pop * 100) if pop else float("nan")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Année affichée", y_end)
    c2.metric("Pays avec estimation", n_pays)
    c3.metric("Personnes en phase 3 ou plus", f"{n_pers / 1e6:,.1f} M" if n_pers else "n.d.")
    c4.metric("Part de la population analysée", f"{part:.1f} %" if pop else "n.d.")
    st.caption(
        "Ces chiffres ne portent que sur les pays ayant une estimation cette année-là : "
        "ce n'est pas un total pour toute l'Afrique."
    )

    st.subheader("Carte")
    if years_in_range:
        map_year = st.select_slider("Année", options=years_in_range, value=years_in_range[-1])
        mdf = f[f["year_of_reference"] == map_year]
        vmax = float(max(f["share_pct"].max(skipna=True), 1)) if f["share_pct"].notna().any() else 100
        fig = px.choropleth(
            mdf,
            locations="iso3",
            color="share_pct",
            hover_name="country_name_fr",
            hover_data={"iso3": False, "share_pct": ":.0f", "phase3plus_n": ":,.0f", "methodology": True},
            scope="africa",
            color_continuous_scale="YlOrRd",
            range_color=(0, vmax),
            labels={
                "share_pct": "% en phase 3+",
                "phase3plus_n": "Personnes en phase 3+",
                "methodology": "Méthode",
            },
        )
        fig.update_geos(showcountries=True, countrycolor="#8a8a8a", showframe=False, bgcolor="rgba(0,0,0,0)")
        fig.update_layout(margin=dict(l=0, r=0, t=10, b=0), height=520)
        st.plotly_chart(fig, width="stretch")
        st.caption(
            "Les pays sans couleur n'ont pas d'estimation cette année-là (hors périmètre, données indisponibles, "
            "ou hors des sous-régions sélectionnées). L'Afrique du Nord n'est pas dans la base."
        )

    st.subheader("Évolution par sous-région")
    r_plot = region[
        (region["sub_region"].isin(sel_regions + ["Africa (total)"]))
        & (region["year_of_reference"].between(*y_range))
    ]
    fig = px.line(
        r_plot,
        x="year_of_reference",
        y="share_pct",
        color="region_fr",
        markers=True,
        hover_data={"n_countries_with_data": True, "share_pct": ":.1f", "region_fr": False},
        labels={
            "year_of_reference": "Année",
            "share_pct": "% de la population analysée en phase 3+",
            "region_fr": "Sous-région",
            "n_countries_with_data": "Pays avec estimation",
        },
    )
    fig.update_layout(margin=dict(l=0, r=0, t=10, b=0), height=420, legend_title_text="")
    st.plotly_chart(fig, width="stretch")
    tot = region[(region["sub_region"] == "Africa (total)") & (region["year_of_reference"].between(*y_range))]
    if not tot.empty:
        st.caption(
            f"Le nombre de pays avec estimation varie de {int(tot['n_countries_with_data'].min())} à "
            f"{int(tot['n_countries_with_data'].max())} selon les années : une hausse ou une baisse peut venir "
            "d'un changement de couverture et pas seulement d'une évolution de la situation."
        )

# --------------------------------------------------------------------------- pays
with tab_country:
    if f_est.empty:
        st.info("Aucune estimation pour la sélection actuelle.")
    else:
        names = sorted(f_est["country_name_fr"].unique())
        last_year = int(f_est["year_of_reference"].max())
        defaut = (
            f_est[f_est["year_of_reference"] == last_year].nlargest(5, "share_pct")["country_name_fr"].tolist()
        )

        st.subheader("Évolution dans le temps")
        sel_countries = st.multiselect("Pays", names, default=defaut)
        if sel_countries:
            d = f_est[f_est["country_name_fr"].isin(sel_countries)]
            fig = px.line(
                d,
                x="year_of_reference",
                y="share_pct",
                color="country_name_fr",
                markers=True,
                hover_data={"methodology": True, "share_pct": ":.0f", "country_name_fr": False},
                labels={
                    "year_of_reference": "Année",
                    "share_pct": "% de la population en phase 3+",
                    "country_name_fr": "Pays",
                    "methodology": "Méthode",
                },
            )
            fig.update_layout(margin=dict(l=0, r=0, t=10, b=0), height=420, legend_title_text="")
            st.plotly_chart(fig, width="stretch")
            st.caption("Les années sans point n'ont pas d'estimation pour ce pays.")

        st.subheader("Classement")
        col_a, col_b = st.columns(2)
        years_est = sorted(f_est["year_of_reference"].unique())
        rank_year = col_a.selectbox("Année", years_est, index=len(years_est) - 1)
        top_n = col_b.slider("Nombre de pays", 5, 30, 15)
        rk = f_est[f_est["year_of_reference"] == rank_year].nlargest(top_n, "share_pct").sort_values("share_pct")
        fig = px.bar(
            rk,
            x="share_pct",
            y="country_name_fr",
            color="region_fr",
            orientation="h",
            hover_data={"phase3plus_n": ":,.0f", "share_pct": ":.0f", "region_fr": False},
            labels={
                "share_pct": "% de la population en phase 3+",
                "country_name_fr": "",
                "region_fr": "Sous-région",
                "phase3plus_n": "Personnes en phase 3+",
            },
        )
        fig.update_layout(margin=dict(l=0, r=0, t=10, b=0), height=max(320, 26 * len(rk) + 100))
        st.plotly_chart(fig, width="stretch")

        st.subheader("Répartition par phase")
        pays = st.selectbox("Pays", names, index=names.index(defaut[0]) if defaut else 0, key="phase_country")
        p = f_est[f_est["country_name_fr"] == pays].sort_values("year_of_reference")
        fig = go.Figure()
        for label, col in [
            ("Phase 3 (crise)", "phase3_share"),
            ("Phase 4 (urgence)", "phase4_share"),
            ("Phase 5 (catastrophe)", "phase5_share"),
        ]:
            fig.add_bar(
                x=p["year_of_reference"],
                y=p[col] * 100,
                name=label,
                marker_color=PHASE_COLORS[label],
                hovertemplate="%{y:.0f} %<extra>" + label + "</extra>",
            )
        fig.update_layout(
            barmode="stack",
            margin=dict(l=0, r=0, t=10, b=0),
            height=380,
            xaxis_title="Année",
            yaxis_title="% de la population",
            xaxis=dict(dtick=1),
        )
        st.plotly_chart(fig, width="stretch")
        st.caption(
            "Une barre vide signifie que la phase n'est pas renseignée séparément dans la source "
            "(phases regroupées, ou « - »), pas qu'elle est égale à zéro."
        )

# --------------------------------------------------------------------------- facteurs
with tab_drivers:
    dr = drivers[drivers["year_of_reference"].between(*y_range)]
    st.caption(
        "Facteur principal de la crise tel que renseigné par le GRFC. "
        "Les graphiques portent sur tous les pays africains (seule la période est filtrée)."
    )
    if dr.empty:
        st.info("Aucun facteur de crise renseigné pour cette période.")
    else:
        palette = px.colors.qualitative.Safe
        fig = px.bar(
            dr,
            x="year_of_reference",
            y="n_countries",
            color="primary_driver_fr",
            color_discrete_sequence=palette,
            labels={"year_of_reference": "Année", "n_countries": "Nombre de pays", "primary_driver_fr": "Facteur"},
            title="Nombre de pays par facteur principal",
        )
        fig.update_layout(margin=dict(l=0, r=0, t=40, b=0), height=380, legend_title_text="", xaxis=dict(dtick=1))
        st.plotly_chart(fig, width="stretch")

        fig = px.bar(
            dr,
            x="year_of_reference",
            y="phase3plus_n",
            color="primary_driver_fr",
            color_discrete_sequence=palette,
            labels={
                "year_of_reference": "Année",
                "phase3plus_n": "Personnes en phase 3+",
                "primary_driver_fr": "Facteur",
            },
            title="Personnes en phase 3 ou plus selon le facteur principal",
        )
        fig.update_layout(margin=dict(l=0, r=0, t=40, b=0), height=380, legend_title_text="", xaxis=dict(dtick=1))
        st.plotly_chart(fig, width="stretch")
        st.caption("Seuls les pays qui ont à la fois un facteur et un effectif renseignés sont comptés.")

    st.subheader("Détail par pays")
    if f.empty:
        st.info("Aucune donnée pour la sélection.")
    else:
        years_f = sorted(f["year_of_reference"].unique())
        dy = st.selectbox("Année", years_f, index=len(years_f) - 1, key="drv_year")
        det = f[(f["year_of_reference"] == dy) & f["primary_driver"].notna()][
            ["country_name_fr", "region_fr", "primary_driver_fr", "secondary_driver_fr", "share_pct"]
        ].sort_values("share_pct", ascending=False)
        det.columns = ["Pays", "Sous-région", "Facteur principal", "Facteur secondaire", "% en phase 3+"]
        st.dataframe(
            det,
            hide_index=True,
            width="stretch",
            column_config={"% en phase 3+": st.column_config.NumberColumn(format="%.0f")},
        )

# --------------------------------------------------------------------------- qualité
with tab_quality:
    st.markdown(
        "Beaucoup de pays n'ont pas d'estimation chaque année. Cette vue montre où sont les trous, "
        "pour interpréter les graphiques avec prudence."
    )
    q = f.copy()
    q["code"] = q["data_status"].map({"Disponible": 2, "Indisponible": 1, "Hors périmètre GRFC": 0}).fillna(0)
    q = q.sort_values(["sub_region", "country_name_fr"])
    pivot = q.pivot_table(index="country_name_fr", columns="year_of_reference", values="code", aggfunc="max")
    order = q.drop_duplicates("country_name_fr")["country_name_fr"].tolist()
    pivot = pivot.reindex(order)
    if pivot.empty:
        st.info("Aucune donnée pour la sélection.")
    else:
        fig = go.Figure(
            go.Heatmap(
                z=pivot.values,
                x=[str(c) for c in pivot.columns],
                y=pivot.index,
                zmin=0,
                zmax=2,
                colorscale=[
                    [0.0, "#e0e0e0"], [0.3333, "#e0e0e0"],
                    [0.3334, "#f4a582"], [0.6666, "#f4a582"],
                    [0.6667, "#2166ac"], [1.0, "#2166ac"],
                ],
                showscale=False,
                xgap=2,
                ygap=2,
                hovertemplate="%{y}, %{x}<extra></extra>",
            )
        )
        fig.update_layout(
            margin=dict(l=0, r=0, t=10, b=0),
            height=max(400, 20 * len(pivot) + 80),
            yaxis=dict(autorange="reversed", dtick=1),
            xaxis=dict(side="top"),
        )
        st.plotly_chart(fig, width="stretch")
        st.markdown(
            "🟦 Estimation disponible &nbsp;&nbsp; 🟧 Données indisponibles &nbsp;&nbsp; ⬜ Hors périmètre GRFC cette année-là"
        )

        total = len(q)
        avec = int(q["has_phase3plus_estimate"].sum())
        st.metric("Lignes pays-année avec estimation", f"{avec} sur {total}", f"{avec / total * 100:.0f} %", delta_color="off")

        st.subheader("Méthodes d'analyse (lignes avec estimation)")
        meth = f_est["methodology"].fillna("Non renseignée").value_counts().reset_index()
        meth.columns = ["Méthode", "Lignes"]
        fig = px.bar(meth.sort_values("Lignes"), x="Lignes", y="Méthode", orientation="h")
        fig.update_layout(margin=dict(l=0, r=0, t=10, b=0), height=max(250, 32 * len(meth) + 80))
        st.plotly_chart(fig, width="stretch")
        st.caption(
            "Les méthodes (IPC, CH, FEWS NET, CARI...) ne sont pas strictement comparables entre elles : "
            "les comparaisons entre pays sont à nuancer."
        )

# --------------------------------------------------------------------------- données
with tab_data:
    cols = {
        "country_name_fr": "Pays",
        "iso3": "ISO3",
        "region_fr": "Sous-région",
        "year_of_reference": "Année",
        "data_status": "Statut des données",
        "methodology": "Méthode",
        "population_analysed": "Population analysée",
        "phase3plus_n": "Personnes en phase 3+",
        "share_pct": "% en phase 3+",
        "primary_driver_fr": "Facteur principal",
        "secondary_driver_fr": "Facteur secondaire",
    }
    table = f[list(cols)].rename(columns=cols).sort_values(["Pays", "Année"])
    st.dataframe(
        table,
        hide_index=True,
        width="stretch",
        column_config={"% en phase 3+": st.column_config.NumberColumn(format="%.0f")},
    )
    st.download_button(
        "Télécharger en CSV",
        table.to_csv(index=False).encode("utf-8-sig"),
        file_name="insecurite_alimentaire_afrique.csv",
        mime="text/csv",
    )
    st.caption(f"{len(table)} lignes. Source : GRFC. Traitement : DuckDB et dbt.")
