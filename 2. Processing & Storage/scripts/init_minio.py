"""
MinIO S3 Bucket & Prefix Provisioning Script
Phase 2.2: MinIO S3 Object Storage & Bucket Initialization
CampusFlow — End-to-End Data Processing Platform
"""

import argparse
import logging
import os
import sys
from typing import List, Tuple
import boto3
from botocore.client import Config
from botocore.exceptions import ClientError, EndpointConnectionError

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("init_minio")

STANDARD_PREFIXES: List[str] = [
    "raw/rest_api/",
    "raw/csv_batch/",
    "raw/kafka_stream/",
    "delta/bronze_canteen_transactions/",
    "delta/silver_canteen_transactions/",
    "quarantine/invalid_transactions/",
]


def get_s3_client(
    endpoint_url: str,
    access_key: str,
    secret_key: str,
    region: str = "us-east-1",
):
    """Create a configured boto3 S3 client."""
    return boto3.client(
        "s3",
        endpoint_url=endpoint_url,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name=region,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


def ensure_bucket(s3_client, bucket_name: str, region: str = "us-east-1") -> bool:
    """
    Ensure bucket exists. Returns True if created, False if already exists.
    Idempotent: does not raise error if bucket already exists.
    """
    try:
        s3_client.head_bucket(Bucket=bucket_name)
        logger.info(f"Bucket '{bucket_name}' already exists.")
        return False
    except ClientError as e:
        error_code = str(e.response.get("Error", {}).get("Code", ""))
        # 404 / NoSuchBucket indicates bucket needs to be created
        if error_code in ("404", "NoSuchBucket"):
            logger.info(f"Bucket '{bucket_name}' does not exist. Creating...")
            if region == "us-east-1":
                s3_client.create_bucket(Bucket=bucket_name)
            else:
                s3_client.create_bucket(
                    Bucket=bucket_name,
                    CreateBucketConfiguration={"LocationConstraint": region},
                )
            logger.info(f"Bucket '{bucket_name}' created successfully.")
            return True
        else:
            raise


def ensure_prefixes(s3_client, bucket_name: str, prefixes: List[str]) -> Tuple[int, int]:
    """
    Ensure standard prefixes exist by writing zero-byte marker objects (.gitkeep).
    Returns (created_count, skipped_count).
    """
    created_count = 0
    skipped_count = 0
    for prefix in prefixes:
        normalized_prefix = prefix.strip("/") + "/"
        marker_key = f"{normalized_prefix}.gitkeep"
        try:
            s3_client.head_object(Bucket=bucket_name, Key=marker_key)
            logger.info(f"Prefix '{normalized_prefix}' already initialized.")
            skipped_count += 1
        except ClientError as e:
            error_code = str(e.response.get("Error", {}).get("Code", ""))
            if error_code in ("404", "NoSuchKey"):
                logger.info(f"Initializing prefix '{normalized_prefix}'...")
                s3_client.put_object(
                    Bucket=bucket_name,
                    Key=marker_key,
                    Body=b"",
                    ContentType="application/octet-stream",
                )
                logger.info(f"Created marker '{marker_key}'.")
                created_count += 1
            else:
                raise
    return created_count, skipped_count


def parse_args():
    parser = argparse.ArgumentParser(
        description="Initialize CampusFlow MinIO S3 bucket and standard directory prefixes."
    )
    parser.add_argument(
        "--endpoint",
        default=os.getenv("MINIO_ENDPOINT", "http://localhost:9000"),
        help="MinIO S3 endpoint URL (default: env MINIO_ENDPOINT or http://localhost:9000)",
    )
    parser.add_argument(
        "--access-key",
        default=os.getenv("AWS_ACCESS_KEY_ID", os.getenv("MINIO_ROOT_USER", "minioadmin")),
        help="S3 Access Key ID (default: minioadmin)",
    )
    parser.add_argument(
        "--secret-key",
        default=os.getenv(
            "AWS_SECRET_ACCESS_KEY", os.getenv("MINIO_ROOT_PASSWORD", "minioadmin123")
        ),
        help="S3 Secret Access Key (default: minioadmin123)",
    )
    parser.add_argument(
        "--bucket",
        default=os.getenv("MINIO_BUCKET_NAME", "campusflow"),
        help="MinIO bucket name (default: campusflow)",
    )
    parser.add_argument(
        "--region",
        default=os.getenv("AWS_DEFAULT_REGION", "us-east-1"),
        help="AWS/S3 region (default: us-east-1)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    logger.info("========================================")
    logger.info("CAMPUSFLOW MINIO S3 INITIALIZER")
    logger.info("========================================")
    logger.info(f"Endpoint   : {args.endpoint}")
    logger.info(f"Bucket     : {args.bucket}")
    logger.info(f"Region     : {args.region}")

    try:
        s3 = get_s3_client(
            endpoint_url=args.endpoint,
            access_key=args.access_key,
            secret_key=args.secret_key,
            region=args.region,
        )
        # Check connection
        s3.list_buckets()
        logger.info("Successfully connected to MinIO S3 API.")

        # Ensure bucket
        created = ensure_bucket(s3, args.bucket, region=args.region)

        # Ensure standard prefixes
        created_prefixes, skipped_prefixes = ensure_prefixes(
            s3, args.bucket, STANDARD_PREFIXES
        )

        logger.info("========================================")
        logger.info("INITIALIZATION SUMMARY")
        logger.info("========================================")
        logger.info(f"Bucket '{args.bucket}' status: {'CREATED' if created else 'EXISTING'}")
        logger.info(
            f"Prefixes initialized : {created_prefixes} created, {skipped_prefixes} existing"
        )
        logger.info("Status: PASSED")
        logger.info("========================================")
        return 0
    except EndpointConnectionError as e:
        logger.error(f"Cannot connect to MinIO endpoint '{args.endpoint}': {e}")
        return 1
    except Exception as e:
        logger.error(f"Initialization failed: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
