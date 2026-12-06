"""Create private local credentials once. Never overwrites an existing .env."""

import base64
import os
import secrets
import socket
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def free_port(first, reserved=()):
    for port in range(first, first + 20):
        if port in reserved:
            continue
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("No free local port for the development stack.")


def main():
    target = ROOT / ".env"
    if target.exists():
        print(".env already exists; preserving its configuration.")
        return
    values = {
        key: secrets.token_hex(24)
        for key in (
            "POSTGRES_PASSWORD",
            "AIRFLOW_DB_PASSWORD",
            "MLFLOW_DB_PASSWORD",
            "BACKEND_DB_PASSWORD",
            "PIPELINE_DB_PASSWORD",
            "PGADMIN_PASSWORD",
            "S3_SECRET_KEY",
            "AIRFLOW_ADMIN_PASSWORD",
            "AIRFLOW_SECRET_KEY",
            "JWT_SECRET",
        )
    }
    values.update(
        POSTGRES_DB="finapp",
        POSTGRES_USER="finapp",
        PGADMIN_EMAIL="admin@example.com",
        S3_ACCESS_KEY="finapp_local",
        AIRFLOW_UID="50000",
        AIRFLOW_ADMIN_USERNAME="admin",
        AIRFLOW_ADMIN_EMAIL="admin@example.com",
        AIRFLOW_API_USERNAME="admin",
        AIRFLOW_API_PASSWORD=values["AIRFLOW_ADMIN_PASSWORD"],
        AIRFLOW_FERNET_KEY=base64.urlsafe_b64encode(os.urandom(32)).decode(),
    )
    reserved = set()
    for key, first in {
        "POSTGRES_PORT": 55432,
        "BACKEND_PORT": 8001,
        "AIRFLOW_PORT": 8081,
        "S3_PORT": 9010,
        "S3_CONSOLE_PORT": 9011,
    }.items():
        port = free_port(first, reserved)
        reserved.add(port)
        values[key] = str(port)
    with target.open("x", encoding="utf-8", newline="\n") as file:
        file.write("\n".join(f"{key}={value}" for key, value in values.items()) + "\n")
    print("Created private .env; credentials were not printed.")
    print(
        f"API: http://localhost:{values['BACKEND_PORT']} | Airflow: http://localhost:{values['AIRFLOW_PORT']}"
    )


if __name__ == "__main__":
    main()
