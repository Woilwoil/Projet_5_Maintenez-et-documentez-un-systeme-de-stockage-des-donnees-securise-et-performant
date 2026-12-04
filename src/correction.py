import logging
import re
from pathlib import Path

import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("correction")

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_CSV = BASE_DIR / "data" / "healthcare_dataset.csv"
OUTPUT_CSV = BASE_DIR / "data" / "healthcare_dataset_clean.csv"
NEGATIVE_REPORT = BASE_DIR / "data" / "negative_billing_report.csv"

COLUMN_MAP = {
    "Name": "name", "Age": "age", "Gender": "gender", "Blood Type": "blood_type",
    "Medical Condition": "medical_condition", "Date of Admission": "date_of_admission",
    "Doctor": "doctor", "Hospital": "hospital", "Insurance Provider": "insurance_provider",
    "Billing Amount": "billing_amount", "Room Number": "room_number",
    "Admission Type": "admission_type", "Discharge Date": "discharge_date",
    "Medication": "medication", "Test Results": "test_results",
}

TEXT_COLS = ["name", "gender", "blood_type", "medical_condition", "doctor",
             "hospital", "insurance_provider", "admission_type",
             "medication", "test_results"]

# Suffixes à garder en majuscules ou à casse particulière (str.title() les déformerait)
UPPER_TOKENS = {"MD", "DDS", "DVM", "II", "III", "IV"}
SPECIAL_TOKENS = {"PHD": "PhD"}


def smart_title(name: str) -> str:
    """Met les noms en casse 'Prénom Nom' sans déformer MD, DDS, PhD, etc."""
    words = re.sub(r"\s+", " ", name).strip().split(" ")
    result = []
    for word in words:
        key = word.upper().rstrip(".")
        dot = "." if word.endswith(".") else ""
        if key in UPPER_TOKENS:
            result.append(key + dot)
        elif key in SPECIAL_TOKENS:
            result.append(SPECIAL_TOKENS[key] + dot)
        else:
            result.append(word.title())
    return " ".join(result)


def load_raw(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    log.info("CSV brut lu : %d lignes, %d colonnes", *df.shape)
    return df


def check_columns(df: pd.DataFrame) -> None:
    missing = set(COLUMN_MAP) - set(df.columns)
    if missing:
        raise ValueError(f"Colonnes manquantes dans le CSV : {missing}")


def correct(df: pd.DataFrame) -> pd.DataFrame:
    df = df.rename(columns=COLUMN_MAP)

    # 1. Texte : espaces parasites (début, fin, doubles)
    for col in TEXT_COLS:
        df[col] = df[col].str.strip().str.replace(r"\s+", " ", regex=True)

    # 2. Noms : casse homogène
    irregular = (df["name"] != df["name"].map(smart_title)).sum()
    df["name"] = df["name"].map(smart_title)
    log.info("Noms corrigés (casse) : %d", irregular)

    # 3. Typage explicite
    df["age"] = df["age"].astype("int32")
    df["room_number"] = df["room_number"].astype("int32")
    df["billing_amount"] = df["billing_amount"].astype("float64").round(2)
    df["date_of_admission"] = pd.to_datetime(df["date_of_admission"], errors="raise")
    df["discharge_date"] = pd.to_datetime(df["discharge_date"], errors="raise")

    # 4. Doublons (après normalisation, pour détecter les doublons cachés)
    before = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    log.info("Doublons supprimés : %d", before - len(df))

    return df


def report_anomalies(df: pd.DataFrame) -> None:
    """Anomalies signalées mais NON corrigées : décision à valider avec le client."""
    negatives = df[df["billing_amount"] < 0]
    log.info("Montants négatifs (conservés) : %d", len(negatives))
    if len(negatives):
        negatives.to_csv(NEGATIVE_REPORT, index=False)
        log.info("Rapport des montants négatifs : %s", NEGATIVE_REPORT)


def validate(df: pd.DataFrame) -> None:
    """Contrôles de qualité sur le résultat : une erreur stoppe le script."""
    assert len(df.columns) == 15, "Nombre de colonnes inattendu"
    assert df.isna().sum().sum() == 0, "Valeurs manquantes détectées"
    assert df.duplicated().sum() == 0, "Doublons restants"
    assert (df["discharge_date"] >= df["date_of_admission"]).all(), "Sortie avant entrée"
    assert df["age"].between(0, 120).all(), "Âge aberrant"
    for col in TEXT_COLS:
        assert (df[col] == df[col].str.strip()).all(), f"Espaces parasites dans {col}"
    log.info("Contrôles de qualité : OK")


def save(df: pd.DataFrame, path: Path) -> None:
    out = df.copy()
    out["date_of_admission"] = out["date_of_admission"].dt.strftime("%Y-%m-%d")
    out["discharge_date"] = out["discharge_date"].dt.strftime("%Y-%m-%d")
    out.to_csv(path, index=False)
    log.info("CSV corrigé écrit : %s (%d lignes)", path, len(out))


def main() -> None:
    raw = load_raw(INPUT_CSV)
    check_columns(raw)
    clean = correct(raw)
    report_anomalies(clean)
    validate(clean)
    save(clean, OUTPUT_CSV)
    log.info("Bilan : %d lignes en entrée, %d en sortie", len(raw), len(clean))


if __name__ == "__main__":
    main()