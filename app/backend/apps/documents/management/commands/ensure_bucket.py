import boto3
from botocore.client import Config
from botocore.exceptions import ClientError
from django.conf import settings
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create the S3 (SeaweedFS) bucket for document storage if it does not exist (idempotent)."

    def handle(self, *args, **options):
        bucket = settings.S3_BUCKET
        client = boto3.client(
            "s3",
            endpoint_url=settings.S3_ENDPOINT_URL,
            aws_access_key_id=settings.S3_ACCESS_KEY,
            aws_secret_access_key=settings.S3_SECRET_KEY,
            region_name=settings.S3_REGION,
            config=Config(signature_version="s3v4", s3={"addressing_style": settings.S3_ADDRESSING_STYLE}),
        )
        try:
            client.head_bucket(Bucket=bucket)
            self.stdout.write(f"Bucket '{bucket}' already exists.")
            return
        except ClientError:
            pass
        client.create_bucket(Bucket=bucket)
        self.stdout.write(self.style.SUCCESS(f"Created bucket '{bucket}'."))
