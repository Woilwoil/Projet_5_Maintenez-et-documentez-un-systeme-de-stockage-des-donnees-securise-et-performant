import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
src = pd.read_csv(BASE_DIR / "data" / "healthcare_dataset_clean.csv")
exp = pd.read_csv(BASE_DIR / "data" / "export" / "patients_export.csv")

# Même colonnes dans le même ordre pour comparer
exp = exp[src.columns]
keys = list(src.columns)
src = src.sort_values(keys).reset_index(drop=True)
exp = exp.sort_values(keys).reset_index(drop=True)

print("Nombre de lignes identique :", len(src) == len(exp), f"({len(src)} / {len(exp)})")
print("Contenu strictement identique :", src.equals(exp))
print("Somme des montants :", round(src['billing_amount'].sum(), 2), "/", round(exp['billing_amount'].sum(), 2))