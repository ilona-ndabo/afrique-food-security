# Insécurité alimentaire aiguë en Afrique (GRFC 2016-2025)

Projet data : Excel brut -> DuckDB -> dbt -> application Streamlit, orchestré par Airflow et documenté avec dbt docs.
Une analyse exploratoire en pandas (nettoyage justifié, distributions, corrélations) est dans un notebook, et
ses cinq conclusions principales sont dans [`INSIGHTS.md`](INSIGHTS.md).

```
data/raw/grfc_afi_database_...xlsx      fichier source (GRFC)
        |
        |  Airflow : tâche ingest_grfc  (scripts/ingest_grfc.py)
        v
DuckDB  raw.grfc_afi                    données brutes, en texte
        |
        |  dbt : staging, marts, tests
        v
DuckDB  staging.stg_grfc_afi            nettoyé, typé, toutes régions
        marts.fct_food_insecurity_africa    pays x année (48 pays africains)
        marts.agg_region_year               sous-région x année
        marts.agg_driver_year               facteur de crise x année
        |
        v
Streamlit (app/streamlit_app.py)        tableau de bord
dbt docs  (static_index.html)           catalogue de données
```

## Structure

| Dossier / fichier | Rôle |
|---|---|
| `dags/grfc_pipeline.py` | DAG Airflow : ingestion, dbt seed, run, test, docs |
| `scripts/ingest_grfc.py` | Charge l'Excel dans DuckDB (schéma `raw`) |
| `dbt_project/` | Modèles, seeds, tests et documentation dbt |
| `app/streamlit_app.py` | Application Streamlit (7 onglets, filtre « indicateur ») |
| `notebooks/01_nettoyage_et_eda.ipynb` | Nettoyage pandas, outliers, analyse exploratoire, corrélations, export CSV |
| `INSIGHTS.md` | Cinq conclusions chiffrées et précautions de lecture |
| `data/raw/` | Fichier Excel source |
| `data/processed/grfc_afrique_clean.csv` | Données africaines nettoyées (export du notebook) |
| `data/warehouse.duckdb` | Base DuckDB (créée par le pipeline) |

## Installation

Testé avec Python 3.13.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows : .venv\Scripts\activate
pip install -r requirements.txt
```

## Lancer le pipeline sans Airflow (le plus simple pour commencer)

```bash
# depuis la racine du projet
python scripts/ingest_grfc.py

cd dbt_project
dbt seed  --profiles-dir .
dbt run   --profiles-dir .
dbt test  --profiles-dir .
dbt docs generate --static --profiles-dir .
cd ..
```

Chemins relatifs : la base est créée dans `data/warehouse.duckdb`. Pour la placer ailleurs, définissez la
variable d'environnement `DUCKDB_PATH`.

## Lancer le pipeline avec Airflow

Airflow ne fonctionne pas nativement sous Windows : utilisez **WSL2** ou **Docker**. Installez-le dans un
environnement séparé de celui de dbt / Streamlit :

```bash
python -m venv .venv-airflow
source .venv-airflow/bin/activate
pip install -r requirements-airflow.txt

export AIRFLOW_HOME="$PWD/airflow_home"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/dags"
export DBT_BIN="$PWD/.venv/bin/dbt"      # dbt de l'autre environnement

airflow standalone                        # interface sur http://localhost:8080
```

Déclenchez ensuite le DAG `grfc_food_security_pipeline` depuis l'interface. Les identifiants de connexion
s'affichent dans le terminal au premier démarrage.

Pour tester sans interface : `airflow dags test grfc_food_security_pipeline`.

Variables facultatives : `PIPELINE_PYTHON` (interpréteur avec duckdb, pandas, openpyxl), `DBT_BIN`,
`DUCKDB_PATH`, `GRFC_XLSX_PATH`.

## Application Streamlit

```bash
streamlit run app/streamlit_app.py
```

Sept onglets : vue d'ensemble (carte, évolution), pays, facteurs de crise, **distribution** (histogramme, box plot,
valeurs aberrantes), **corrélations** (matrice Spearman ou Pearson, nuage de points), qualité des données et données.
Le filtre **Indicateur** de la barre latérale choisit entre la **proportion** (% de la population analysée) et
l'**effectif** (nombre de personnes) : le premier compare les pays à égalité, le second mesure l'ampleur humanitaire,
et les deux ne classent pas les pays de la même façon (voir `INSIGHTS.md`).

La carte utilise des fonds de carte chargés depuis Internet par Plotly : une connexion est nécessaire pour
l'afficher. DuckDB n'accepte qu'un seul processus en écriture : ne lancez pas le pipeline pendant que
quelqu'un consulte l'application.

## Notebook d'analyse

```bash
pip install -r requirements-notebook.txt      # ajoute jupyterlab, matplotlib, seaborn, scipy
jupyter lab notebooks/01_nettoyage_et_eda.ipynb
```

Il lit l'Excel brut et fait en pandas : `info()`, `describe()`, valeurs manquantes, nettoyage des types et des
libellés, imputation justifiée et limitée, valeurs aberrantes (IQR et Z-score), puis l'analyse exploratoire
(statistiques descriptives, distributions, évolution, top et flop 10, comparaison régionale, corrélations).
Il exporte `data/processed/grfc_afrique_clean.csv` et **vérifie que son nettoyage donne les mêmes données que dbt**
(si la base DuckDB existe, c'est-à-dire après avoir lancé le pipeline).

## Catalogue de données (dbt docs)

Le fichier `dbt_project/target/static_index.html` est un catalogue autonome : ouvrez-le dans un navigateur.
Il contient la description de chaque table et colonne, les tests et le graphe de dépendances (lignage).

Version interactive :

```bash
cd dbt_project
dbt docs generate --profiles-dir .
dbt docs serve --profiles-dir .          # http://localhost:8080 (changez --port si Airflow tourne)
```

## Choix de nettoyage (à connaître)

- **Aucune donnée n'est inventée** : les valeurs non numériques (« - », « N/A », « merged with Phase 2 ») deviennent
  des valeurs manquantes. Le notebook n'impute que ce qui peut être reconstitué sans hypothèse (population totale
  interpolée entre deux années connues, 10 cellules, toutes sur des lignes sans estimation) ; la variable principale
  n'est jamais imputée.
- **Valeurs aberrantes marquées, pas supprimées** : ce sont des situations réelles et graves (Soudan du Sud, Soudan).
- **Pas d'Afrique du Nord** : l'Égypte, l'Algérie, le Maroc, la Tunisie et la Libye sont dans la région MENA du GRFC.
  Le projet couvre 48 pays d'Afrique de l'Ouest, de l'Est, centrale et australe.
- **Noms de pays** corrigés depuis la table `dbt_project/seeds/country_names.csv` (accents corrompus dans la source).
- **Congo** : le fichier source contient deux lignes par an, « Congo » et « Congo - refugees », avec le même code
  COG. Le groupe réfugiés est exclu des totaux par défaut pour éviter les doubles comptages.
- **Couverture inégale** : environ 70 % des lignes pays-année africaines ont une estimation (344 sur 475).
  2025 est partielle. Les agrégats ne portent que sur les pays avec estimation, et leur nombre varie selon
  les années : une hausse n'est pas forcément une dégradation.
- **Phases 1 et 2** souvent fusionnées dans la source, la répartition fine n'est donc pas toujours disponible.
- **Méthodes différentes** (IPC, CH, FEWS NET, CARI...) : les comparaisons entre pays sont à nuancer.

## Tests de qualité (dbt)

Bloquants : clés uniques, valeurs attendues (régions, facteurs, statuts), cohérence pays/noms,
effectif en phase 3+ jamais supérieur à la population analysée.
Avertissements (2 en l'état) : pourcentage hors de 0 à 1 (Sénégal 2021, 101 % dû à un arrondi) et
proportion sans effectif correspondant (Zambie 2016 et 2017).

## Licence et citation

Les données viennent du GRFC (Global Report on Food Crises). Vérifiez leurs conditions d'utilisation et
citez la source dans votre travail.
