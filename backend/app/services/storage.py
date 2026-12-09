
from typing import BinaryIO

from botocore.exceptions import ClientError

from app.core.storage import get_s3_client


# Buckets utilizados pelo FinApp
BUCKETS = {
    "bronze",
    "quarantine",
    "datasets",
    "mlflow",
}


def _validate_bucket(bucket: str) -> None:
    """Verifica se o bucket pertence à estrutura do FinApp."""
    if bucket not in BUCKETS:
        raise ValueError(f"Bucket não permitido: {bucket}")


def upload_file(
    file: BinaryIO,
    bucket: str,
    object_key: str,
    content_type: str | None = None,
) -> dict:
    """Envia um arquivo para o armazenamento S3."""
    _validate_bucket(bucket)

    extra_args = {}

    if content_type:
        extra_args["ContentType"] = content_type

    client = get_s3_client()

    client.upload_fileobj(
        file,
        bucket,
        object_key,
        ExtraArgs=extra_args,
    )

    return {
        "bucket": bucket,
        "key": object_key,
    }


def get_file(bucket: str, object_key: str) -> dict:
    """Recupera um objeto do armazenamento S3."""
    _validate_bucket(bucket)

    client = get_s3_client()

    return client.get_object(
        Bucket=bucket,
        Key=object_key,
    )


def delete_file(bucket: str, object_key: str) -> None:
    """Exclui um objeto do armazenamento S3."""
    _validate_bucket(bucket)

    client = get_s3_client()

    client.delete_object(
        Bucket=bucket,
        Key=object_key,
    )


def file_exists(bucket: str, object_key: str) -> bool:
    """Verifica se determinado objeto existe no bucket."""
    _validate_bucket(bucket)

    client = get_s3_client()

    try:
        client.head_object(
            Bucket=bucket,
            Key=object_key,
        )
        return True

    except ClientError as error:
        error_code = error.response.get("Error", {}).get("Code")

        if error_code in ("404", "NoSuchKey", "NotFound"):
            return False

        raise
