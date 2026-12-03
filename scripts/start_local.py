"""Start the local API in the background and open the actual application URL."""

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

from local_mysql import ensure_mysql

ROOT = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1:8000"


def running():
    try:
        with urllib.request.urlopen(f"{URL}/health", timeout=1) as response:
            return json.load(response).get("service") == "andromeda-extratos"
    except (OSError, ValueError, urllib.error.URLError):
        return False


def main():
    ensure_mysql()
    subprocess.run(
        [sys.executable, "-m", "app.database.init_db"],
        cwd=ROOT,
        env={**os.environ, "PYTHONPATH": str(ROOT / "src/backend")},
        check=True,
    )
    if not running():
        output = ROOT / "artifacts/local-server"
        output.mkdir(parents=True, exist_ok=True)
        flags = (
            subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
            if os.name == "nt"
            else 0
        )
        with (output / "server.log").open("a", encoding="utf-8") as log:
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "app.main:app",
                    "--app-dir",
                    str(ROOT / "src/backend"),
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "8000",
                ],
                cwd=ROOT,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                creationflags=flags,
            )
        for _ in range(60):
            if process.poll() is not None:
                raise RuntimeError(f"Não foi possível iniciar. Consulte {output / 'server.log'}")
            if running():
                (output / "server.pid").write_text(str(process.pid), encoding="ascii")
                break
            time.sleep(0.25)
        else:
            process.terminate()
            process.wait(timeout=10)
            raise RuntimeError("O servidor não respondeu a tempo.")
    webbrowser.open(URL)
    print(f"Andrômeda disponível em {URL}")
    print("O servidor continua em segundo plano. MySQL conectado e tabelas inicializadas.")


if __name__ == "__main__":
    main()
