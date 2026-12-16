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
import numpy as np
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

# Deux façons de mesurer la même réalité (voir la barre latérale)
INDICATEURS = {
    "Proportion (% de la population analysée)": {"col": "share_pct", "label": "% de la population en phase 3+"},
    "Effectif (nombre de personnes)": {"col": "phase3plus_n", "label": "Personnes en phase 3+"},
}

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
fact["phase4_pct"] = fact["phase4_share"] * 100
fact["phase5_pct"] = fact["phase5_share"] * 100
fact["share_analysed_pct"] = fact["share_population_analysed"] * 100
# Les effectifs et populations sont très asymétriques : on les étudie en log10 (0 impossible en log -> manquant)
_n = fact["phase3plus_n"].astype("float64")
_pop = fact["total_population"].astype("float64")
fact["log10_n"] = np.log10(_n.where(_n > 0))
fact["log10_pop"] = np.log10(_pop.where(_pop > 0))
fact["region_fr"] = fact["sub_region"].map(REGION_FR)
region["share_pct"] = region["phase3plus_share"] * 100
region["region_fr"] = region["sub_region"].map(REGION_FR)

# --------------------------------------------------------------------------- filtres
st.sidebar.header("Filtres")
indic_nom = st.sidebar.radio(
    "Indicateur",
    list(INDICATEURS),
    help=(
        "La proportion compare des pays de tailles différentes sur le même pied : le Soudan du Sud (56 %) "
        "est plus touché que le Nigéria (16 %, chiffres 2024). L'effectif mesure l'ampleur humanitaire : "
        "le Nigéria compte plus de personnes (31,8 M) que le Soudan du Sud (7,1 M). "
        "Ce choix s'applique à la carte, aux évolutions et au classement."
    ),
)
IND = INDICATEURS[indic_nom]
IND_COL, IND_LABEL = IND["col"], IND["label"]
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

tab_overview, tab_country, tab_drivers, tab_dist, tab_corr, tab_quality, tab_data = st.tabs(
    ["Vue d'ensemble", "Pays", "Facteurs de crise", "Distribution", "Corrélations", "Qualité des données", "Données"]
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
        vmax = float(max(f[IND_COL].max(skipna=True), 1)) if f[IND_COL].notna().any() else 100
        fig = px.choropleth(
            mdf,
            locations="iso3",
            color=IND_COL,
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
        fig.update_coloraxes(colorbar_title=IND_LABEL.replace(" en phase 3+", ""))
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
        y=IND_COL,
        color="region_fr",
        markers=True,
        hover_data={"n_countries_with_data": True, "share_pct": ":.1f", "phase3plus_n": ":,.0f", "region_fr": False},
        labels={
            "year_of_reference": "Année",
            "share_pct": "% de la population analysée en phase 3+",
            "phase3plus_n": "Personnes en phase 3+",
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
            f_est[f_est["year_of_reference"] == last_year].nlargest(5, IND_COL)["country_name_fr"].tolist()
        )

        st.subheader("Évolution dans le temps")
        sel_countries = st.multiselect("Pays", names, default=defaut)
        if sel_countries:
            d = f_est[f_est["country_name_fr"].isin(sel_countries)]
            fig = px.line(
                d,
                x="year_of_reference",
                y=IND_COL,
                color="country_name_fr",
                markers=True,
                hover_data={"methodology": True, "share_pct": ":.0f", "phase3plus_n": ":,.0f", "country_name_fr": False},
                labels={
                    "year_of_reference": "Année",
                    "share_pct": "% de la population en phase 3+",
                    "phase3plus_n": "Personnes en phase 3+",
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
        rk = f_est[f_est["year_of_reference"] == rank_year].nlargest(top_n, IND_COL).sort_values(IND_COL)
        fig = px.bar(
            rk,
            x=IND_COL,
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

# --------------------------------------------------------------------------- distribution
with tab_dist:
    st.markdown(
        "Comment les valeurs se répartissent-elles ? Un histogramme montre la forme de la distribution, "
        "un box plot résume la médiane, la dispersion et les **valeurs aberrantes** (règle de l'IQR : "
        "au-delà de 1,5 fois l'écart interquartile)."
    )
    if f_est.empty:
        st.info("Aucune estimation pour la sélection actuelle.")
    else:
        MESURES = {
            "Part en phase 3+ (%)": ("share_pct", False),
            "Effectif en phase 3+ (personnes)": ("phase3plus_n", True),
            "Part en phase 4 (%)": ("phase4_pct", False),
            "Population totale": ("total_population", True),
            "Part de la population analysée (%)": ("share_analysed_pct", False),
        }
        c1, c2, c3 = st.columns(3)
        mesure = c1.selectbox("Variable", list(MESURES), key="dist_var")
        annees_d = sorted(f_est["year_of_reference"].unique())
        annee_d = c2.selectbox("Année", ["Toutes les années"] + annees_d, key="dist_year")
        par_region = c3.checkbox("Séparer par sous-région", value=False, key="dist_split")

        col_d, est_asym = MESURES[mesure]
        dd = f_est if annee_d == "Toutes les années" else f_est[f_est["year_of_reference"] == annee_d]
        dd = dd.dropna(subset=[col_d])
        log_d = False
        if est_asym:
            log_d = st.checkbox(
                "Échelle logarithmique (recommandé : cette variable est très asymétrique)", value=True, key="dist_log"
            )
            if log_d:
                dd = dd[dd[col_d] > 0]

        if dd.empty:
            st.info("Aucune valeur pour ce choix.")
        else:
            x_col = "x_plot"
            dd = dd.assign(**{x_col: np.log10(dd[col_d]) if log_d else dd[col_d]})
            axe = f"log10({mesure})" if log_d else mesure
            nbins = st.slider("Nombre de classes", 5, 50, 25, key="dist_bins")

            fig = px.histogram(
                dd,
                x=x_col,
                nbins=nbins,
                marginal="box",
                color="region_fr" if par_region else None,
                barmode="overlay" if par_region else "relative",
                opacity=0.75 if par_region else 1,
                hover_data={"country_name_fr": True, "year_of_reference": True, x_col: False},
                labels={x_col: axe, "region_fr": "Sous-région", "country_name_fr": "Pays", "year_of_reference": "Année"},
            )
            fig.update_layout(margin=dict(l=0, r=0, t=10, b=0), height=460, legend_title_text="", yaxis_title="Lignes pays-année")
            st.plotly_chart(fig, width="stretch")
            if log_d:
                st.caption("Sur l'échelle log10 : 4 = 10 000, 5 = 100 000, 6 = 1 million, 7 = 10 millions.")

            # Statistiques descriptives et valeurs aberrantes (IQR), sur l'échelle réelle
            ser = dd[col_d]
            q1, q3 = ser.quantile([0.25, 0.75])
            iqr = q3 - q1
            bas, haut = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            hors = dd[(ser < bas) | (ser > haut)]
            m1, m2, m3, m4, m5 = st.columns(5)
            m1.metric("Lignes", f"{len(ser)}")
            m2.metric("Médiane", f"{ser.median():,.1f}")
            m3.metric("Moyenne", f"{ser.mean():,.1f}")
            m4.metric("Asymétrie", f"{ser.skew():.2f}")
            m5.metric("Valeurs aberrantes (IQR)", f"{len(hors)}")
            if ser.skew() > 1:
                st.caption(
                    "Asymétrie positive forte : la moyenne est tirée vers le haut par quelques valeurs élevées, "
                    "la médiane décrit mieux le cas « typique »."
                )
            if len(hors):
                with st.expander(f"Voir les {len(hors)} valeurs aberrantes"):
                    st.dataframe(
                        hors[["country_name_fr", "year_of_reference", col_d]]
                        .rename(columns={"country_name_fr": "Pays", "year_of_reference": "Année", col_d: mesure})
                        .sort_values(mesure, ascending=False),
                        hide_index=True,
                        width="stretch",
                    )
                    st.caption(
                        "Ce ne sont pas des erreurs : ce sont souvent les pays les plus touchés, "
                        "que l'étude cherche justement à repérer. Elles ne sont donc pas supprimées."
                    )

        st.subheader("Comparer des groupes (box plot)")
        GROUPES = {
            "Sous-région": "region_fr",
            "Année": "year_of_reference",
            "Méthode d'analyse": "methodology",
            "Facteur principal": "primary_driver_fr",
        }
        gcol1, gcol2 = st.columns(2)
        groupe = gcol1.selectbox("Grouper par", list(GROUPES), key="box_group")
        mesure_b = gcol2.selectbox("Variable", ["Part en phase 3+ (%)", "Part en phase 4 (%)"], key="box_var")
        col_b = MESURES[mesure_b][0]
        bd = f_est.dropna(subset=[col_b, GROUPES[groupe]])
        if bd.empty:
            st.info("Aucune valeur pour ce choix.")
        else:
            bd = bd.assign(**{GROUPES[groupe]: bd[GROUPES[groupe]].astype(str)}).sort_values(GROUPES[groupe])
            fig = px.box(
                bd,
                x=GROUPES[groupe],
                y=col_b,
                points="outliers",
                hover_data={"country_name_fr": True, "year_of_reference": True},
                labels={GROUPES[groupe]: groupe, col_b: mesure_b, "country_name_fr": "Pays", "year_of_reference": "Année"},
            )
            fig.update_layout(margin=dict(l=0, r=0, t=10, b=0), height=420)
            st.plotly_chart(fig, width="stretch")
            if groupe == "Sous-région" or groupe == "Méthode d'analyse":
                st.caption(
                    "Attention : en Afrique de l'Ouest, toutes les analyses utilisent le Cadre Harmonisé (CH) et aucune autre "
                    "région ne l'utilise. L'effet de la région et celui de la méthode ne peuvent pas être séparés."
                )

# --------------------------------------------------------------------------- corrélations
with tab_corr:
    st.markdown(
        "Quelles variables évoluent ensemble ? Une corrélation mesure un lien, **jamais une cause**. "
        "Certaines sont mécaniques : la phase 4 fait partie de la phase 3+, leurs parts montent donc ensemble par construction."
    )
    VARS = {
        "Part en phase 3+ (%)": "share_pct",
        "Part en phase 4 (%)": "phase4_pct",
        "Part en phase 5 (%)": "phase5_pct",
        "log10 effectif en phase 3+": "log10_n",
        "log10 population totale": "log10_pop",
        "Part de la population analysée (%)": "share_analysed_pct",
        "Année": "year_of_reference",
    }
    if f_est.empty:
        st.info("Aucune estimation pour la sélection actuelle.")
    else:
        cc1, cc2 = st.columns([3, 1])
        choisies = cc1.multiselect("Variables de la matrice", list(VARS), default=list(VARS), key="corr_vars")
        methode = cc2.radio(
            "Coefficient",
            ["Spearman", "Pearson"],
            key="corr_method",
            help=(
                "Spearman compare les rangs : il résiste aux valeurs extrêmes et aux relations non linéaires. "
                "Pearson mesure une relation linéaire et est sensible aux valeurs extrêmes."
            ),
        )
        if len(choisies) < 2:
            st.info("Choisissez au moins deux variables.")
        else:
            cols = [VARS[v] for v in choisies]
            M = f_est[cols].rename(columns={VARS[v]: v for v in choisies}).corr(method=methode.lower())
            M_aff = M.where(np.tril(np.ones(M.shape, dtype=bool)))   # triangle inférieur seulement
            fig = px.imshow(
                M_aff,
                text_auto=".2f",
                zmin=-1,
                zmax=1,
                color_continuous_scale="RdBu_r",
                aspect="auto",
            )
            fig.update_layout(margin=dict(l=0, r=0, t=10, b=0), height=max(380, 60 * len(choisies) + 120), coloraxis_colorbar_title="")
            st.plotly_chart(fig, width="stretch")
            st.caption(
                f"Coefficient de {methode}, calculé deux à deux sur les lignes où les deux valeurs sont connues "
                "(aucune valeur n'est remplacée par une moyenne). Lecture : proche de 0 = pas de lien ; "
                "autour de ±0,3 = lien faible ; ±0,5 = modéré ; ±0,7 et plus = fort."
            )

        st.subheader("Nuage de points")
        sc1, sc2, sc3 = st.columns(3)
        xv = sc1.selectbox("Axe X", list(VARS), index=list(VARS).index("log10 population totale"), key="sc_x")
        yv = sc2.selectbox("Axe Y", list(VARS), index=0, key="sc_y")
        taille = sc3.checkbox("Taille des points = effectif en phase 3+", value=False, key="sc_size")
        xc, yc = VARS[xv], VARS[yv]
        if xc == yc:
            st.info("Choisissez deux variables différentes.")
        else:
            sd = f_est.dropna(subset=[xc, yc]).copy()
            if taille:
                sd = sd.dropna(subset=["phase3plus_n"])
            if len(sd) < 3:
                st.info("Pas assez de lignes avec les deux valeurs.")
            else:
                fig = px.scatter(
                    sd,
                    x=xc,
                    y=yc,
                    color="region_fr",
                    size="phase3plus_n" if taille else None,
                    size_max=34,
                    hover_name="country_name_fr",
                    hover_data={"year_of_reference": True, "region_fr": False, xc: ":.2f", yc: ":.2f"},
                    labels={xc: xv, yc: yv, "region_fr": "Sous-région", "year_of_reference": "Année"},
                    opacity=0.7,
                )
                if sd[xc].nunique() > 1:
                    pente, ordonnee = np.polyfit(sd[xc], sd[yc], 1)
                    xs = np.linspace(sd[xc].min(), sd[xc].max(), 50)
                    fig.add_scatter(x=xs, y=pente * xs + ordonnee, mode="lines", name="Droite des moindres carrés",
                                    line=dict(color="black", width=1.5), hoverinfo="skip")
                fig.update_layout(margin=dict(l=0, r=0, t=10, b=0), height=480, legend_title_text="")
                st.plotly_chart(fig, width="stretch")

                rho = sd[xc].corr(sd[yc], method="spearman")
                r = sd[xc].corr(sd[yc], method="pearson")
                k1, k2, k3 = st.columns(3)
                k1.metric("Spearman", f"{rho:.2f}")
                k2.metric("Pearson", f"{r:.2f}")
                k3.metric("Lignes", len(sd))
                st.caption(
                    "Chaque point est un pays une année donnée : les points d'un même pays ne sont pas indépendants, "
                    "la corrélation décrit donc un ordre de grandeur, pas un test statistique."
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
