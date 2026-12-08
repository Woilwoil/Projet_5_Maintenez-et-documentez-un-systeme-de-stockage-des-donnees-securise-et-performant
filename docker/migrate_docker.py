import logging
import os
from urllib.parse import quote_plus

import pandas as pd
from pymongo import ASCENDING, MongoClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("migration")

CSV_PATH = os.getenv("CSV_PATH", "/app/data/patients_export.csv")
DB_NAME = os.getenv("MONGO_DB", "healthcare")
COLLECTION_NAME = os.getenv("MONGO_COLLECTION", "patients")
BATCH_SIZE = 5000


def get_client():
    host = os.getenv("MONGO_HOST", "mongo")
    port = os.getenv("MONGO_PORT", "27017")
    user = os.environ["MONGO_USER"]
    pwd = os.environ["MONGO_PASSWORD"]
    auth_db = os.getenv("MONGO_AUTH_DB", "healthcare")
    uri = f"mongodb://{quote_plus(user)}:{quote_plus(pwd)}@{host}:{port}/{DB_NAME}?authSource={auth_db}"
    return MongoClient(uri, serverSelectionTimeoutMS=10000)


def load_csv(path):
    df = pd.read_csv(path, parse_dates=["date_of_admission", "discharge_date"])
    log.info("CSV lu : %d lignes, %d colonnes (%s)", *df.shape, path)
    return df


def insert(df):
    coll = get_client()[DB_NAME][COLLECTION_NAME]
    coll.drop()  # idempotence : relancer = même résultat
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