# Use S3 dataset storage with encrypted credentials

## Status

Accepted

## Date

2026-12-05

## Context

Researchers often keep recordings in S3-compatible buckets rather than on a local disk.
Whombat needs to list and read that audio through the same interface it uses for local files.
To reach private buckets, Whombat has to save access credentials, which must not be exposed if only the database leaks.

## Decision

Whombat datasets can reference recordings that are already in an S3-compatible bucket.
A built-in S3 backend will let the Python API discover and read those recordings using the same storage interface as local audio.
Whombat will encrypt any credentials it saves so that a database-only disclosure does not reveal access keys.

## Bucket configuration and locators

The backend in `whombat.core.storages.s3` implements `DatasetStorage` and is registered as `s3`.
It uses `s3fs`, the S3 filesystem implementation for `fsspec`, for discovery and seekable binary reads.
This fits Whombat’s audio readers directly; using Boto3 alone would require Whombat to implement seekable reads over S3 byte-range requests or download objects before reading them.

The versioned config contains the bucket and optional prefix, endpoint URL, region, and addressing style.
The Python config accepts `auto`, `path`, and `virtual` addressing styles, defaulting to `auto`, to accommodate providers with different endpoint requirements.
AWS S3 uses the SDK’s standard endpoint resolution.
Custom endpoints are supplied by trusted operators; use HTTPS for remote services.

Locators are object keys relative to the storage root: the bucket and, when configured, its prefix.
With prefix `surveys/2026`, the locator `marsh/dawn.wav` identifies `surveys/2026/marsh/dawn.wav`.
Prefix configuration accepts leading and trailing slash aliases.
The backend uses a slash-delimited prefix boundary, validates locators as relative keys, and rejects absolute paths, URIs, and traversal components.
A recording’s saved locator stays the same if the bucket or prefix changes and the relative key still identifies the same recording.

Discovery recursively returns supported audio objects under the root, using the local backend’s audio extension rules.
An accessible root with no matching audio yields an empty list.
The status check probes access to the configured root.
An absent object in accessible storage makes `has_locator` return `False` and `open_recording` raise `RecordingNotFoundError`.
Permission errors and storage unavailability retain their distinct Whombat errors; a status check reports those failures through `StorageStatus`.

## Authentication and persistence

Whombat supports three credential sources: the SDK’s default credential chain, a named AWS profile, or an explicit access-key ID and secret access key.
Ambient workload roles are preferred for hosted AWS deployments; named profiles can select providers that refresh credentials.
The named profile selector is part of a separate, validated Pydantic secrets model, alongside an optional explicit key pair. Supplying both a profile and an explicit pair is a configuration error.
The saved credentials schema represents long-lived key pairs; refreshable credentials come from the SDK’s providers.
`s3fs` handles authentication in all three modes.

A nullable `dataset_storage.secrets` column holds the encrypted JSON payload as an opaque token.
Existing local storage rows and S3 rows using the SDK credential chain have a null value. A selected profile is encrypted with the secrets payload and cannot be retrieved for display after it is set.
The Python dataset API validates inputs and encrypts explicit secrets before writing them.
Paths that construct backends from stored datasets decrypt and validate the payload and pass the secrets separately through `build_storage(config, secrets=...)`.
The S3 backend receives credentials in memory; the persistence layer owns encryption.
Normal serialization and representations exclude secrets, and validation errors and logs omit credential values.
This change is delivered through the Python backend and a database migration.

## Encryption and key management

Use `cryptography` as a direct dependency and keep the Fernet operations in a provider-independent core module.
Fernet supplies authenticated encryption for small credential payloads and keeps S3 configuration independent of any external encryption service.
Use a dedicated encryption key distinct from application token-signing keys.

Deployments can set `WHOMBAT_ENCRYPTION_KEYS` at runtime to a JSON array of Fernet key strings, with the active key first, or supply the key ring through a read-only mounted secret file.
The local fallback is a dedicated key file in Whombat’s app data directory, honoring `WHOMBAT_DATA_DIR`. On POSIX, Whombat creates it with owner-only permissions (for example, `0600`); on Windows, the key file inherits its parent directory’s ACL. Operators using a custom or shared `WHOMBAT_DATA_DIR` on Windows must restrict that ACL to the Whombat account.
Create the local key on first use when encrypting new secrets.
If the key is missing or incorrect when reading an existing token, report a configuration error and preserve the stored value.
Protect key backups separately from database backups: a copy of the entire app data directory can contain both the local key and the database.

[`MultiFernet`](https://cryptography.io/en/stable/fernet/#multifernet) encrypts with the first key and can decrypt with any configured key.
For a rolling rotation, first distribute both keys with the old key active; finish switching every running instance to the new key active before rotating stored credentials.
Run the rotation in a maintenance window with no concurrent stored-credential updates.
Retain the old key through migration and as long as retained backups may need it; the rotation command does not identify which key encrypted a row or prove that no old-key ciphertext remains.
See [OWASP’s key management guidance](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html) for key separation and lifecycle guidance.

## Verification and developer guidance

The backend test suite exercises prefix isolation, locator validation, and storage failures with a focused S3 test double.
A pytest fixture starts Moto's HTTP server for integration tests that exercise listing, existence, status, missing objects and buckets, and seekable reads through `s3fs`.
Python API tests cover saving and reopening a dataset with explicit credentials, ciphertext at rest, and failures when decryption is unavailable.

The Developer Guide will explain how to configure AWS S3 and a compatible service, scope bucket listing and object reads to the dataset prefix, select an authentication method, and manage the encryption key ring.
Upload and other write operations are a separate storage-interface decision.

## Consequences

- Datasets can use S3-compatible storage, and `s3fs` becomes a dependency of the backend.
- Saved credentials depend on an encryption key ring.
  Operators must protect and back up keys separately from database backups, and rotate them in a maintenance window.
- A missing or incorrect key makes stored credentials unreadable until it is restored, and Whombat preserves the stored value instead of discarding it.
- Whombat reads from S3 only; uploading and other write operations need a separate storage-interface decision.
