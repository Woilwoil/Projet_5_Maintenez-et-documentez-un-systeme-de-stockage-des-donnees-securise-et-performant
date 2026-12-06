import logging
from pathlib import Path

import pandas as pd
from pymongo import ASCENDING, MongoClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("migration")

BASE_DIR = Path(__file__).resolve().parent.parent
CSV_PATH = BASE_DIR / "data" / "healthcare_dataset_clean.csv"
MONGO_URI = "mongodb://localhost:27017"
DB_NAME = "healthcare"
COLLECTION_NAME = "patients"
BATCH_SIZE = 5000


def load_csv(path):
    df = pd.read_csv(path, parse_dates=["date_of_admission", "discharge_date"])
    log.info("CSV corrigé lu : %d lignes, %d colonnes", *df.shape)
    return df


def insert(df):
    client = MongoClient(MONGO_URI)
    coll = client[DB_NAME][COLLECTION_NAME]

    coll.drop()  # idempotence : relancer le script donne le même résultat
    records = df.to_dict("records")
    for i in range(0, len(records), BATCH_SIZE):
        coll.insert_many(records[i:i + BATCH_SIZE])
    log.info("Documents insérés : %d", coll.count_documents({}))
    return coll


def create_indexes(coll):
    coll.create_index([("name", ASCENDING), ("date_of_admission", ASCENDING)])
    coll.create_index("medical_condition")
    coll.create_index("hospital")
    coll.create_index("doctor")
    log.info("Index créés : %s", list(coll.index_information()))


def main():
    df = load_csv(CSV_PATH)
    coll = insert(df)
    create_indexes(coll)


if __name__ == "__main__":
    main()