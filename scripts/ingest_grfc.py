"""
Ingestion : fichier Excel GRFC (insécurité alimentaire aiguë) -> DuckDB (schéma `raw`).

Aucun nettoyage ici : tout est chargé en texte, tel quel. Le nettoyage et le typage
sont faits par dbt (modèle `stg_grfc_afi`). On sépare ainsi "charger" et "transformer".

Utilisation :
    python scripts/ingest_grfc.py
Variables d'environnement (facultatives) :
    GRFC_XLSX_PATH  chemin du fichier Excel
    DUCKDB_PATH     chemin de la base DuckDB
"""

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_XLSX = PROJECT_DIR / "data" / "raw" / "grfc_afi_database_2016-2025_september_update.xlsx"
DEFAULT_DB = PROJECT_DIR / "data" / "warehouse.duckdb"

# Noms propres des 33 colonnes, dans l'ordre du fichier Excel.
# On renomme par position car les en-têtes d'origine contiennent des fautes
# ("Pupulation"), des retours à la ligne et des doubles espaces.
COLONNES = [
    "iso3", "country_raw", "region", "grfc_edition", "year_of_reference",
    "selected_in_grfc", "selection_criteria", "population_group_selected",
    "data_available", "source", "population_group_analysed", "methodology",
    "total_population", "population_analysed", "pct_population_analysed",
    "analysis_period",
    "phase3plus_n", "phase3plus_pct", "phase3plus_lower_n", "phase3plus_lower_pct",
    "phase1_n", "phase1_pct", "phase2_n", "phase2_pct", "phase3_n", "phase3_pct",
    "phase4_n", "phase4_pct", "phase5_n", "phase5_pct",
    "primary_driver", "secondary_driver", "tertiary_driver",
]


def ingest(xlsx_path: Path, db_path: Path) -> int:
    if not xlsx_path.exists():
        raise FileNotFoundError(f"Fichier introuvable : {xlsx_path}")

    # dtype=str : on garde les valeurs brutes (y compris les "-") ; dbt fera le typage.
    df = pd.read_excel(xlsx_path, dtype=str)

    if df.shape[1] != len(COLONNES):
        raise ValueError(
            f"Le fichier a {df.shape[1]} colonnes, {len(COLONNES)} attendues. "
            "La structure du fichier GRFC a peut-être changé."
        )
    en_tete_1 = str(df.columns[0]).strip().lower()
    if not en_tete_1.startswith("iso"):
        raise ValueError(f"Première colonne inattendue : {df.columns[0]!r}")

    df.columns = COLONNES
    df = df.dropna(how="all")
    df["_source_file"] = xlsx_path.name
    df["_ingested_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")

    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path))
    try:
        con.execute("CREATE SCHEMA IF NOT EXISTS raw")
        con.register("df_grfc", df)
        con.execute("CREATE OR REPLACE TABLE raw.grfc_afi AS SELECT * FROM df_grfc")
        n = con.execute("SELECT count(*) FROM raw.grfc_afi").fetchone()[0]
    finally:
        con.close()
    return n


if __name__ == "__main__":
    xlsx = Path(os.environ.get("GRFC_XLSX_PATH", DEFAULT_XLSX))
    db = Path(os.environ.get("DUCKDB_PATH", DEFAULT_DB))
    lignes = ingest(xlsx, db)
    print(f"OK : {lignes} lignes chargées dans {db} (raw.grfc_afi)")
    sys.exit(0)
