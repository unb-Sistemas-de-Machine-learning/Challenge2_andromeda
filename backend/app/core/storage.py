
import os
from functools import lru_cache

import boto3
from botocore.config import Config


@lru_cache
def get_s3_client():
    """
    Cria e reutiliza o cliente S3 para comunicação com o SILO.
    """

    endpoint_url = os.getenv(
        "S3_ENDPOINT_URL",
        "http://minio:9000",
    )

    access_key = os.getenv("S3_ACCESS_KEY")
    secret_key = os.getenv("S3_SECRET_KEY")

    if not access_key or not secret_key:
        raise RuntimeError(
            "As credenciais S3 não foram configuradas."
        )

    return boto3.client(
        "s3",
        endpoint_url=endpoint_url,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name=os.getenv("S3_REGION", "us-east-1"),
        config=Config(
            signature_version="s3v4",
        ),
    )
