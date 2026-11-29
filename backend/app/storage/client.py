import os

from minio import Minio


def get_storage():
    return Minio(
        endpoint=os.getenv("MINIO_ENDPOINT", "localhost:9000"),
        access_key=os.getenv("MINIO_ACCESS_KEY", "servicebay"),
        secret_key=os.getenv(
            "MINIO_SECRET_KEY", "servicebay_dev_password"
        ),
        secure=os.getenv("MINIO_SECURE", "false").lower() == "true",
    )


def get_bucket_name():
    return os.getenv("MINIO_BUCKET", "repair-audio")
