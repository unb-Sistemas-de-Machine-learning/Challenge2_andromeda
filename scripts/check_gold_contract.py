"""Read-only handoff check: never classifies or writes to Gold."""

import argparse
import json
import os

from finapp_common.contracts import CONTRACT_VERSION
from finapp_common.ingestion import gold_input_for_import
from sqlalchemy import URL, create_engine


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("import_id")
    parser.add_argument(
        "--local", action="store_true", help="Use local .env credentials as the pipeline role."
    )
    args = parser.parse_args()
    if args.local:
        from verify_integration import local_env

        values = local_env()
        url = URL.create(
            "postgresql+psycopg",
            username="pipeline",
            password=values["PIPELINE_DB_PASSWORD"],
            host="127.0.0.1",
            port=int(values.get("POSTGRES_PORT", "5432")),
            database=values["POSTGRES_DB"],
        )
    else:
        url = os.environ["PIPELINE_DB_URL"]
    engine = create_engine(url, pool_pre_ping=True)
    try:
        with engine.connect() as conn:
            rows = gold_input_for_import(conn, args.import_id)
        if not rows:
            raise SystemExit("No committed Silver rows for this import.")
        print(
            json.dumps(
                {
                    "contract_version": CONTRACT_VERSION,
                    "transactions": len(rows),
                    "all_categories_null": all(r.categoria is None for r in rows),
                }
            )
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
