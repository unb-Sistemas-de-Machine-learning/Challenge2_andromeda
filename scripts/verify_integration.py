"""Run against the local Compose services using disposable databases and fake data."""

import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import URL

ROOT = Path(__file__).resolve().parents[1]


def local_env():
    values = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip("\"'")
    return values


def configure():
    values = local_env()
    admin = URL.create(
        "postgresql+psycopg",
        username=values["POSTGRES_USER"],
        password=values["POSTGRES_PASSWORD"],
        host="127.0.0.1",
        port=int(values.get("POSTGRES_PORT", "5432")),
        database=values["POSTGRES_DB"],
    )
    os.environ.update(
        {
            "TEST_ADMIN_URL": admin.render_as_string(hide_password=False),
            "TEST_BACKEND_PASSWORD": values["BACKEND_DB_PASSWORD"],
            "TEST_PIPELINE_PASSWORD": values["PIPELINE_DB_PASSWORD"],
            "S3_ENDPOINT_URL": f"http://127.0.0.1:{values.get('S3_PORT', '9000')}",
            "S3_ACCESS_KEY": values["S3_ACCESS_KEY"],
            "S3_SECRET_KEY": values["S3_SECRET_KEY"],
            "S3_REGION": "us-east-1",
            "JWT_SECRET": values["JWT_SECRET"],
            "AWS_REQUEST_CHECKSUM_CALCULATION": "when_required",
            "AWS_RESPONSE_CHECKSUM_VALIDATION": "when_required",
        }
    )
    return values


def main():
    configure()
    from botocore.exceptions import ClientError
    from finapp_common.storage import s3_client

    storage = s3_client()
    for bucket in ("bronze", "quarantine"):
        try:
            storage.head_bucket(Bucket=bucket)
        except ClientError as error:
            if error.response["Error"]["Code"] not in {"404", "NoSuchBucket", "NotFound"}:
                raise
            storage.create_bucket(Bucket=bucket)
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--disable-warnings", *sys.argv[1:]],
        cwd=ROOT,
    )
    raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
