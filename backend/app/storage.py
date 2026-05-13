import os
import boto3
from botocore.config import Config

S3_ENDPOINT = os.getenv("S3_ENDPOINT")
S3_REGION = os.getenv("S3_REGION", "us-east-1")
S3_ACCESS_KEY = os.getenv("S3_ACCESS_KEY")
S3_SECRET_KEY = os.getenv("S3_SECRET_KEY")

def s3_client():
    return boto3.client(
        "s3",
        endpoint_url=S3_ENDPOINT,
        aws_access_key_id=S3_ACCESS_KEY,
        aws_secret_access_key=S3_SECRET_KEY,
        region_name=S3_REGION,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )

def presign_put(bucket: str, key: str, content_type: str, expires_sec: int = 900) -> str:
    client = s3_client()
    return client.generate_presigned_url(
        "put_object",
        Params={"Bucket": bucket, "Key": key, "ContentType": content_type},
        ExpiresIn=expires_sec,
    )


def upload_bytes(bucket: str, key: str, content_type: str, data: bytes) -> None:
    """Upload raw bytes directly to S3/MinIO (used for bulk CV import)."""
    client = s3_client()
    client.put_object(Bucket=bucket, Key=key, ContentType=content_type, Body=data)

""" def presign_get(bucket: str, key: str, expires_sec: int = 300):
    client = s3_client()
    return client.generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket, "Key": key},
        ExpiresIn=expires_sec,
    )
"""