import logging
from pathlib import Path

import pandas as pd
from pymongo import MongoClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("export")

BASE_DIR = Path(__file__).resolve().parent.parent
EXPORT_DIR = BASE_DIR / "data" / "export"
MONGO_URI = "mongodb://localhost:27017"
DB_NAME = "healthcare"
COLLECTION_NAME = "patients"


def export_collection():
    coll = MongoClient(MONGO_URI)[DB_NAME][COLLECTION_NAME]
    df = pd.DataFrame(list(coll.find({}, {"_id": 0})))  # _id exclu : champ technique
    log.info("Documents lus dans MongoDB : %d", len(df))

    for col in ["date_of_admission", "discharge_date"]:
        df[col] = pd.to_datetime(df[col]).dt.strftime("%Y-%m-%d")

    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = EXPORT_DIR / "patients_export.csv"
    json_path = EXPORT_DIR / "patients_export.json"
    df.to_csv(csv_path, index=False)
    df.to_json(json_path, orient="records", force_ascii=False, indent=2)
    log.info("Exports écrits : %s et %s", csv_path, json_path)
    return df


if __name__ == "__main__":
    export_collection()