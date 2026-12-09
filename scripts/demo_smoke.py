"""Exercise the isolated demo API with fictional data through the gateway."""

import json
import time
import urllib.error
import urllib.request
from http.cookies import SimpleCookie
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
BASE = "http://localhost:3001/api"


def settings():
    values = {}
    for line in (ROOT / ".env.demo").read_text(encoding="utf-8").splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            values[key] = value
    return values


def call(method, path, payload=None, content_type=None, cookie=None):
    headers = {}
    if content_type:
        headers["Content-Type"] = content_type
    if cookie:
        headers["Cookie"] = cookie
    request = urllib.request.Request(BASE + path, data=payload, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.headers, error.read()


def require(status, expected, action):
    if status not in expected:
        raise RuntimeError(f"{action} falhou: HTTP {status}.")


def main():
    values = settings()
    email = values["DEMO_USER_EMAIL"]
    password = values["DEMO_USER_PASSWORD"]
    user = json.dumps({"email": email, "password": password, "consent_training": False}).encode()
    status, _, _ = call("POST", "/auth/register", user, "application/json")
    require(status, {201, 409}, "Cadastro sintético")

    status, headers, _ = call("POST", "/auth/login", user, "application/json")
    require(status, {200}, "Login sintético")
    cookies = SimpleCookie()
    cookies.load(headers.get("Set-Cookie", ""))
    if "finapp_access_token" not in cookies:
        raise RuntimeError("Cookie de sessão ausente.")
    cookie_header = f"finapp_access_token={cookies['finapp_access_token'].value}"
    cookie_flags = headers.get("Set-Cookie", "").lower()
    if not all(flag in cookie_flags for flag in ("secure", "httponly", "samesite=lax")):
        raise RuntimeError("Cookie de sessão não possui os atributos esperados.")
    status, _, _ = call("GET", "/auth/me", cookie=cookie_header)
    require(status, {200}, "Sessão sintética")

    boundary = f"finapp-demo-{uuid4().hex}"
    csv_data = (
        "Data;Descrição;Valor\n"
        "01/08/2026;Mercado Fictício;-89,90\n"
        "02/08/2026;Salário Fictício;1500,00\n"
        "03/08/2026;Transporte Fictício;-18,50\n"
    ).encode("utf-8")
    parts = [
        (f"--{boundary}\r\nContent-Disposition: form-data; name=\"account_key\"\r\n\r\n"
         "demo-sintetico\r\n").encode(),
        (f"--{boundary}\r\nContent-Disposition: form-data; name=\"arquivo\"; filename=\"demo.csv\"\r\n"
         "Content-Type: text/csv\r\n\r\n").encode() + csv_data + b"\r\n",
        f"--{boundary}--\r\n".encode(),
    ]
    status, _, body = call("POST", "/imports", b"".join(parts),
                           f"multipart/form-data; boundary={boundary}", cookie_header)
    require(status, {200, 202}, "Upload sintético")
    import_id = json.loads(body)["import_id"]

    for _ in range(90):
        status, _, body = call("GET", f"/imports/{import_id}", cookie=cookie_header)
        require(status, {200}, "Consulta da importação")
        state = json.loads(body)["status"]
        if state in {"silver_ready", "classified", "done"}:
            break
        if state in {"failed", "rejected"}:
            raise RuntimeError(f"Importação sintética terminou em {state}.")
        time.sleep(2)
    else:
        raise RuntimeError("Tempo esgotado aguardando o processamento sintético.")

    status, _, body = call("GET", f"/imports/{import_id}/transactions", cookie=cookie_header)
    require(status, {200}, "Consulta dos lançamentos sintéticos")
    count = len(json.loads(body))
    if count != 3:
        raise RuntimeError(f"Esperados 3 lançamentos sintéticos; recebidos {count}.")
    print(f"OK: login, cookie seguro, API, upload, processamento e {count} lançamentos sintéticos.")


if __name__ == "__main__":
    main()
