"""Moto-backed API integration coverage for credentialed S3 storage."""

from uuid import uuid4

import boto3
import pytest
from botocore.config import Config
from cryptography.fernet import Fernet
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import api, schemas
from whombat.core.storages.s3 import (
    S3DatasetStorageConfig,
    S3DatasetStorageSecrets,
)


@pytest.mark.s3_integration
async def test_get_storage_reads_s3_using_decrypted_secrets(
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    moto_s3_endpoint: str,
    s3_client_timeouts: Config,
) -> None:
    monkeypatch.setenv(
        "WHOMBAT_ENCRYPTION_KEYS",
        f'["{Fernet.generate_key().decode("ascii")}"]',
    )
    bucket = f"whombat-api-{uuid4().hex}"
    client = boto3.client(
        "s3",
        endpoint_url=moto_s3_endpoint,
        region_name="us-east-1",
        config=s3_client_timeouts,
        aws_access_key_id="test-access-key",
        aws_secret_access_key="test-secret-key",
    )
    client.create_bucket(Bucket=bucket)
    client.put_object(Bucket=bucket, Key="calls/call.wav", Body=b"audio")
    config = S3DatasetStorageConfig(
        bucket=bucket,
        region="us-east-1",
        endpoint_url=moto_s3_endpoint,
        addressing_style="path",
    )
    secrets = S3DatasetStorageSecrets(
        access_key_id=SecretStr("test-access-key"),
        secret_access_key=SecretStr("test-secret-key"),
    )
    dataset = await api.datasets.create(
        session,
        name="s3 dataset",
        storage=schemas.DatasetStorageCreate(
            config=config.model_dump(mode="json"), secrets=dict(secrets)
        ),
    )

    storage = await api.datasets.get_storage(session, dataset)

    assert storage.has_locator("calls/call.wav")
