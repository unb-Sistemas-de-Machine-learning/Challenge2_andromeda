
#!/usr/bin/env bash

set -Eeuo pipefail

echo "Inicializando banco de metadados do Airflow..."

airflow db migrate

echo "Verificando usuário administrador..."

python - <<'PY'
import json
import os
import subprocess

username = os.environ["AIRFLOW_ADMIN_USERNAME"]

result = subprocess.run(
    ["airflow", "users", "list", "--output", "json"],
    check=True,
    capture_output=True,
    text=True,
)

users = json.loads(result.stdout)

if any(user.get("username") == username for user in users):
    print(f"Usuário {username} já existe.")
else:
    subprocess.run(
        [
            "airflow", "users", "create",
            "--username", username,
            "--firstname", "FinApp",
            "--lastname", "Admin",
            "--role", "Admin",
            "--email", os.environ["AIRFLOW_ADMIN_EMAIL"],
            "--password", os.environ["AIRFLOW_ADMIN_PASSWORD"],
        ],
        check=True,
    )

print("Inicialização do Airflow concluída.")
PY
