
import os
import time

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError


BUCKETS = [
    "bronze",
    "quarantine",
    "datasets",
    "mlflow",
]

client = boto3.client(
    "s3",
    endpoint_url=os.environ["S3_ENDPOINT_URL"],
    aws_access_key_id=os.environ["S3_ACCESS_KEY"],
    aws_secret_access_key=os.environ["S3_SECRET_KEY"],
    region_name=os.getenv("S3_REGION", "us-east-1"),
    config=Config(
        signature_version="s3v4",
        s3={"addressing_style": "path"},
    ),
)


# Aguarda o SILO responder.
for attempt in range(60):
    try:
        client.list_buckets()
        break
    except Exception:
        if attempt == 59:
            raise

        print("Aguardando o armazenamento S3...")
        time.sleep(2)


# Cria os buckets que ainda não existem.
for bucket in BUCKETS:
    try:
        client.head_bucket(Bucket=bucket)
        print(f"Bucket já existe: {bucket}")

    except ClientError as error:
        response = error.response
        code = response.get("Error", {}).get("Code")
        status = response.get("ResponseMetadata", {}).get(
            "HTTPStatusCode"
        )

        if status != 404 and code not in (
            "404",
            "NoSuchBucket",
            "NotFound",
        ):
            raise

        client.create_bucket(Bucket=bucket)
        print(f"Bucket criado: {bucket}")


print("Inicialização dos buckets concluída.")
