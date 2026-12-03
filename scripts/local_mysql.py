"""Private MySQL instance for Windows development, using an existing MySQL binary.

Never connects to or modifies the user's pre-existing MySQL service. Credentials and
data live only in ignored local files. A configured external DATABASE_URL takes priority.
"""

import json
import os
import secrets
import shutil
import socket
import subprocess
import time
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "data/private/local-mysql"
STATE = PRIVATE / "control.json"


def binary():
    found = shutil.which("mysqld")
    if found:
        return Path(found)
    candidates = sorted(
        Path(os.environ.get("ProgramFiles", "C:/Program Files")).glob(
            "MySQL/MySQL Server */bin/mysqld.exe"
        )
    )
    if candidates:
        return candidates[-1]
    raise RuntimeError(
        "MySQL Server não encontrado. Instale MySQL 8.4 ou configure DATABASE_URL no .env conforme o README."
    )


def available_port():
    for value in range(3307, 3328):
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1", value))
                return value
            except OSError:
                pass
    raise RuntimeError("Nenhuma porta local livre para o MySQL do projeto.")


def connect(state, password=None):
    return pymysql.connect(
        host="127.0.0.1",
        port=state["port"],
        user="root",
        password=state["root_password"] if password is None else password,
        connect_timeout=2,
        charset="utf8mb4",
        autocommit=True,
    )


def verify_instance(connection):
    with connection.cursor() as cursor:
        cursor.execute("SELECT @@datadir")
        actual = Path(cursor.fetchone()[0]).resolve()
    if actual != (PRIVATE / "data").resolve():
        raise RuntimeError("A conexão não aponta para a instância privada deste projeto.")


def start(state, *, fresh=False):
    if not fresh:
        try:
            with connect(state) as connection:
                verify_instance(connection)
                return
        except pymysql.Error:
            pass
    executable = Path(state["binary"])
    arguments = [
        str(executable),
        "--no-defaults",
        f"--basedir={executable.parent.parent}",
        f"--datadir={PRIVATE / 'data'}",
        f"--port={state['port']}",
        "--bind-address=127.0.0.1",
        "--mysqlx=0",
        "--innodb-buffer-pool-size=64M",
        "--console",
    ]
    with (PRIVATE / "server.log").open("a", encoding="utf-8") as log:
        process = subprocess.Popen(
            arguments,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
    for _ in range(120):
        if process.poll() is not None:
            raise RuntimeError(
                "MySQL local não iniciou. Consulte data/private/local-mysql/server.log."
            )
        try:
            with connect(state, "" if fresh else None) as connection:
                verify_instance(connection)
                return
        except pymysql.Error:
            time.sleep(0.25)
    process.terminate()
    process.wait(timeout=15)
    raise RuntimeError("MySQL local não respondeu a tempo.")


def ensure_mysql():
    env_path = ROOT / ".env"
    if os.environ.get("DATABASE_URL"):
        return
    if STATE.exists():
        state = json.loads(STATE.read_text(encoding="utf-8"))
        # An edited .env may point to another database; don't start a server unnecessarily.
        if (
            env_path.exists()
            and f"127.0.0.1:{state['port']}/andromeda_pdf"
            not in env_path.read_text(encoding="utf-8")
        ):
            return
        start(state)
    elif env_path.exists():
        return
    else:
        executable = binary()
        PRIVATE.mkdir(parents=True, exist_ok=True)
        if (PRIVATE / "data").exists():
            raise RuntimeError(
                "Há uma inicialização MySQL incompleta. Preserve data/private/local-mysql e confira os logs."
            )
        state = {
            "binary": str(executable),
            "port": available_port(),
            "root_password": secrets.token_urlsafe(32),
            "app_password": secrets.token_urlsafe(32),
        }
        print("Preparando MySQL exclusivo do projeto...", flush=True)
        with (PRIVATE / "initialize.log").open("w", encoding="utf-8") as log:
            subprocess.run(
                [
                    str(executable),
                    "--no-defaults",
                    f"--basedir={executable.parent.parent}",
                    f"--datadir={PRIVATE / 'data'}",
                    "--initialize-insecure",
                    "--console",
                ],
                stdout=log,
                stderr=log,
                check=True,
                timeout=120,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
        start(state, fresh=True)
        with connect(state, "") as connection, connection.cursor() as cursor:
            verify_instance(connection)
            cursor.execute(
                "ALTER USER 'root'@'localhost' IDENTIFIED BY %s", (state["root_password"],)
            )
            cursor.execute("CREATE DATABASE andromeda_pdf CHARACTER SET utf8mb4")
            cursor.execute(
                "CREATE USER 'andromeda_pdf'@'localhost' IDENTIFIED BY %s", (state["app_password"],)
            )
            cursor.execute(
                "GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, REFERENCES, INDEX ON andromeda_pdf.* TO 'andromeda_pdf'@'localhost'"
            )
        STATE.write_text(json.dumps(state), encoding="utf-8")
    if not env_path.exists():
        with env_path.open("x", encoding="utf-8") as file:
            file.write(
                f"DATABASE_URL=mysql+pymysql://andromeda_pdf:{state['app_password']}@127.0.0.1:{state['port']}/andromeda_pdf?charset=utf8mb4\n"
            )
    print("MySQL do projeto disponível (credenciais somente no .env local).", flush=True)


if __name__ == "__main__":
    ensure_mysql()
