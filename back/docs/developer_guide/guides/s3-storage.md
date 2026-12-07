# Use S3-Compatible Dataset Storage

Whombat can read recordings that already exist in an Amazon S3 bucket or a compatible object store. This guide first covers a regular AWS S3 bucket, then explains how to use a non-AWS compatible service. It also shows how Whombat discovers audio files and how to create a dataset with the Python API.

## Configure an AWS S3 bucket

The built-in [`S3DatasetStorageConfig`][whombat.core.storages.s3.S3DatasetStorageConfig] identifies an existing bucket and, optionally, a prefix within it. The prefix limits which part of the bucket belongs to the dataset.

| Setting | Purpose |
| --- | --- |
| `bucket` | Required name of an existing S3 bucket. |
| `prefix` | Optional key prefix within the bucket. Leading or trailing slashes are removed. |
| `region` | Optional AWS region. Set it here if the AWS credential configuration does not provide it. |

For example:

```python
from whombat.core.storages.s3 import S3DatasetStorageConfig

config = S3DatasetStorageConfig(
    bucket="field-recordings",
    prefix="surveys/2025",
    region="us-west-2",
)
```

## Discover audio files and choose paths

Whombat recursively lists existing objects below the bucket and prefix. It discovers objects whose file extension matches a supported audio format; extension matching is case-insensitive. Supported extensions are `.aiff`, `.au`, `.avr`, `.caf`, `.flac`, `.htk`, `.ircam`, `.mat4`, `.mat5`, `.mp3`, `.mpc2k`, `.nist`, `.ogg`, `.paf`, `.pvf`, `.rf64`, `.sds`, `.svx`, `.voc`, `.w64`, `.wav`, `.wavex`, and `.wve`.

A dataset stores each recording's **path** relative to the bucket and prefix. For bucket `field-recordings` and prefix `surveys/2025`, the path `marsh/dawn.wav` refers to the object `field-recordings/surveys/2025/marsh/dawn.wav`. Do not include the bucket, prefix, or an `s3://` URI in the path. Paths must be relative, use `/` separators, and cannot contain traversal components such as `..`.

[`create_and_register_recordings`][whombat.api.datasets.DatasetAPI.create_and_register_recordings] uses this discovery process to register supported audio objects in a dataset. Whombat reads existing objects; it does not create buckets or upload recordings.

## Choose credentials and permissions

Credentials are separate from the storage config. The [`S3DatasetStorageSecrets`][whombat.core.storages.s3.S3DatasetStorageSecrets] schema accepts one of these options:

- **Explicit key pair:** provide both an access-key ID and secret access key. Do not put real values in source code or commit them to version control.
- **Named profile:** select a profile available to the Whombat process. This is useful for local development.
- **Ambient credentials:** omit `secrets` and let the provider's standard credential chain supply credentials. For hosted AWS deployments, a workload role is usually preferable to long-lived keys.

A profile and explicit key pair cannot be combined, and a key pair must include both values. For AWS S3, grant permission to list objects only within the configured prefix and read objects beneath it. These permissions are commonly represented by `s3:ListBucket` scoped to the prefix and `s3:GetObject` scoped to the corresponding object keys. The backend does not need permission to upload or delete recordings.

## Create a dataset with the Python API

Wrap the config and optional credentials in [`DatasetStorageCreate`][whombat.schemas.datasets.DatasetStorageCreate]. You can pass the backend's Pydantic config and secrets objects directly. The API validates them and encrypts credentials before saving them; normal dataset responses include the storage config, not secret values. See [Protect Saved Storage Credentials](storage-secrets.md) for key setup, backup, and rotation guidance.

This example uses an explicit key pair. Replace the placeholders with values obtained from a secure source; do not hard-code real credentials in an application or notebook.

```python
import asyncio

from whombat import api, schemas
from whombat.core.storages.s3 import (
    S3DatasetStorageConfig,
    S3DatasetStorageSecrets,
)


async def main():
    config = S3DatasetStorageConfig(
        bucket="field-recordings",
        prefix="surveys/2025",
        region="us-west-2",
    )
    credentials = S3DatasetStorageSecrets(
        access_key_id="<access-key-id>",
        secret_access_key="<secret-access-key>",
    )
    storage = schemas.DatasetStorageCreate(
        config=config,
        secrets=credentials,
    )

    async with api.create_session() as session:
        dataset, report = await api.datasets.create_and_register_recordings(
            session,
            name="Spring survey",
            storage=storage,
        )
        await session.commit()
        return dataset, report


asyncio.run(main())
```

If you only want to save the dataset and register recordings later, use [`DatasetAPI.create`][whombat.api.datasets.DatasetAPI.create]. For ambient credentials, construct `DatasetStorageCreate(config=config)` without secrets. For a named profile, use `S3DatasetStorageSecrets(profile="profile-name")` instead of the key pair.

You can replace credentials without changing the bucket config by calling [`DatasetAPI.update_storage_secrets`][whombat.api.datasets.DatasetAPI.update_storage_secrets]. Passing `None` clears saved credentials, allowing the backend to use ambient credentials. The update is part of the caller's database session, so commit the session to persist it.

## Use a non-AWS S3-compatible service

For a compatible service, keep the bucket and prefix settings, then set the options that the provider requires:

| Setting | Purpose |
| --- | --- |
| `endpoint_url` | Provider's S3 API endpoint. Omit it for AWS S3. Use HTTPS for a remote service. |
| `region` | Provider region, when required. |
| `addressing_style` | Controls where the bucket name appears in requests. `auto` lets the SDK choose; `path` puts the bucket in the URL path; `virtual` puts it in the hostname. Use the style required by the provider. |

For example:

```python
config = S3DatasetStorageConfig(
    bucket="field-recordings",
    prefix="surveys/2025",
    endpoint_url="https://objects.example.org",
    region="region-1",
    addressing_style="path",
)
```

Compatible services differ in endpoint, addressing-style, credential, and permission requirements. Check the provider's documentation for the correct values and grant only the permissions needed to list objects under the configured prefix and read those objects.
