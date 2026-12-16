"""
DAG Airflow : pipeline GRFC (insécurité alimentaire en Afrique).

    ingest_grfc  ->  dbt_seed  ->  dbt_run  ->  dbt_test  ->  dbt_docs

1. ingest_grfc : charge le fichier Excel brut dans DuckDB (schéma raw)
2. dbt_seed    : charge les tables de référence (noms de pays, libellés des facteurs)
3. dbt_run     : construit les modèles (staging, marts)
4. dbt_test    : vérifie la qualité des données (les erreurs bloquent, les avertissements non)
5. dbt_docs    : régénère le catalogue de données (dbt docs)

Le DAG se déclenche à la main (schedule=None) car la source est un fichier mis à jour rarement.
Pour une exécution périodique, remplacez par schedule="@monthly" par exemple.

Variables d'environnement utiles (toutes facultatives) :
    PIPELINE_PYTHON   interpréteur Python qui a duckdb, pandas et openpyxl (défaut : celui d'Airflow)
    DBT_BIN           commande dbt (défaut : "dbt")
    DUCKDB_PATH       chemin de la base DuckDB (défaut : data/warehouse.duckdb dans le projet)
    GRFC_XLSX_PATH    chemin du fichier Excel (défaut : data/raw/...xlsx dans le projet)

Compatible Airflow 3 (airflow.sdk).
"""

import os
import sys
from datetime import datetime
from pathlib import Path

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import dag

PROJECT_DIR = Path(__file__).resolve().parents[1]
DBT_DIR = PROJECT_DIR / "dbt_project"

PYTHON = os.environ.get("PIPELINE_PYTHON", sys.executable)
DBT = os.environ.get("DBT_BIN", "dbt")
DUCKDB_PATH = os.environ.get("DUCKDB_PATH", str(PROJECT_DIR / "data" / "warehouse.duckdb"))
XLSX_PATH = os.environ.get(
    "GRFC_XLSX_PATH",
    str(PROJECT_DIR / "data" / "raw" / "grfc_afi_database_2016-2025_september_update.xlsx"),
)

ENV = {"DUCKDB_PATH": DUCKDB_PATH, "GRFC_XLSX_PATH": XLSX_PATH}
DBT_FLAGS = f"--profiles-dir {DBT_DIR} --project-dir {DBT_DIR}"


@dag(
    dag_id="grfc_food_security_pipeline",
    description="GRFC Excel -> DuckDB -> dbt (modèles, tests, documentation)",
    schedule=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    tags=["grfc", "afrique", "dbt", "duckdb"],
)
def grfc_food_security_pipeline():
    ingest_grfc = BashOperator(
        task_id="ingest_grfc",
        bash_command=f'"{PYTHON}" "{PROJECT_DIR}/scripts/ingest_grfc.py"',
        env=ENV,
        append_env=True,
    )

    dbt_seed = BashOperator(
        task_id="dbt_seed",
        bash_command=f"{DBT} seed {DBT_FLAGS}",
        env=ENV,
        append_env=True,
    )

    dbt_run = BashOperator(
        task_id="dbt_run",
        bash_command=f"{DBT} run {DBT_FLAGS}",
        env=ENV,
        append_env=True,
    )

    dbt_test = BashOperator(
        task_id="dbt_test",
        bash_command=f"{DBT} test {DBT_FLAGS}",
        env=ENV,
        append_env=True,
    )

    dbt_docs = BashOperator(
        task_id="dbt_docs",
        bash_command=f"{DBT} docs generate --static {DBT_FLAGS}",
        env=ENV,
        append_env=True,
    )

    ingest_grfc >> dbt_seed >> dbt_run >> dbt_test >> dbt_docs


grfc_food_security_pipeline()
