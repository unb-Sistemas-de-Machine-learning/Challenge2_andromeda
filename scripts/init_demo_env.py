"""Create a private, isolated demo configuration without touching .env."""

import base64
import os
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / ".env.demo"


def main():
    if TARGET.exists():
        print(".env.demo already exists; preserving its credentials.")
        return

    values = {
        key: secrets.token_hex(24)
        for key in (
            "POSTGRES_PASSWORD",
            "AIRFLOW_DB_PASSWORD",
            "MLFLOW_DB_PASSWORD",
            "BACKEND_DB_PASSWORD",
            "PIPELINE_DB_PASSWORD",
            "S3_SECRET_KEY",
            "AIRFLOW_ADMIN_PASSWORD",
            "AIRFLOW_SECRET_KEY",
            "JWT_SECRET",
            "DEMO_USER_PASSWORD",
        )
    }
    values.update(
        POSTGRES_DB="finapp",
        POSTGRES_USER="finapp",
        S3_ACCESS_KEY="finapp_demo",
        AIRFLOW_UID="50000",
        AIRFLOW_ADMIN_USERNAME="admin",
        AIRFLOW_ADMIN_EMAIL="admin@finapp.local",
        AIRFLOW_API_USERNAME="admin",
        AIRFLOW_API_PASSWORD=values["AIRFLOW_ADMIN_PASSWORD"],
        AIRFLOW_FERNET_KEY=base64.urlsafe_b64encode(os.urandom(32)).decode(),
        FINAPP_CLASSIFIER_MODEL_URI="",
        DEMO_USER_EMAIL="demo@example.com",
    )
    with TARGET.open("x", encoding="utf-8", newline="\n") as file:
        file.write("\n".join(f"{key}={value}" for key, value in values.items()) + "\n")
    print("Created .env.demo with private credentials; no values were printed.")


if __name__ == "__main__":
    main()
