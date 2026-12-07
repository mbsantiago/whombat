# Protect Saved Storage Credentials

A dataset storage backend may need credentials, such as an S3 profile name or access-key pair.
Whombat keeps those values separate from the backend configuration and encrypts them before saving them.
This guide explains how to configure the encryption key, protect backups, and rotate keys without losing access to saved credentials.
For S3 settings and Python API examples, see [Use S3-Compatible Dataset Storage](s3-storage.md).

## How saved credentials are protected

When you create a dataset with [`DatasetStorageCreate`][whombat.schemas.datasets.DatasetStorageCreate] or replace credentials with [`DatasetAPI.update_storage_secrets`][whombat.api.datasets.DatasetAPI.update_storage_secrets], the Python API validates the values and encrypts them before writing them to the database.
The encryption key is not stored with the credentials.
Normal dataset responses include the storage configuration but not credential values.

Whombat uses Fernet encryption for these small values.
Keep its key separate from application token-signing keys, and make the same key ring available to every Whombat instance that reads the database.
If the required key is lost, saved credentials cannot be decrypted.

## Configure the encryption key

For deployments, set `WHOMBAT_ENCRYPTION_KEYS` to a JSON array of Fernet key strings.
The first key is used to encrypt new values; any key in the array can decrypt existing values.

```sh
export WHOMBAT_ENCRYPTION_KEYS='["<primary-fernet-key>"]'
```

Generate a Fernet key with the cryptography package, then store it in your deployment's secret manager:

```sh
uv run python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'
```

You can instead set `WHOMBAT_ENCRYPTION_KEY_FILE` to a mounted file containing the same JSON array.
Restrict access to the Whombat process and mount it read-only where possible.
`WHOMBAT_ENCRYPTION_KEYS` takes precedence if both settings are present.

For local development, if neither setting is present, Whombat creates a dedicated `encryption.key` in its application data directory.
`WHOMBAT_DATA_DIR` changes that directory.
On POSIX, Whombat creates the key with owner-only permissions; on Windows, the key file inherits its parent directory's ACL.
If using a custom or shared `WHOMBAT_DATA_DIR` on Windows, restrict that ACL to the Whombat account.
This local fallback is a single key; use an explicitly configured key ring for deployments with multiple instances or when rotating keys.

## Back up keys and data

Back up encryption keys separately and securely from the database.
A database backup alone cannot decrypt saved credentials.
If you back up the whole application data directory, protect it as a bundle because it may contain both the database and the local key.
Keep old keys for as long as any retained backup may contain credentials encrypted with them.

## Rotate encryption keys

Use this sequence to replace an old key:

1. Generate the new key.
   During a rolling deployment, first distribute a ring with the **old key first** and the new key second.
   Every instance can decrypt existing values and continues to write with the old key.
2. Finish switching **every running instance** to a ring with the **new key first** and the old key second.
   Do not start the final rotation until every instance uses this order.
3. Schedule the rotation in a maintenance window with no concurrent stored-credential updates.
   Run the maintenance command with the same database settings as the application:

   ```sh
   whombat datasets rotate-storage-secrets
   ```

   If needed, select a settings file with `--config-path`.

4. Check the report.
   It includes counts of rotated and skipped rows and safe identifiers for failures; it never prints credentials or ciphertext.
   Rows with no credentials are skipped.
   If any rows fail, the command exits nonzero, but successful rotations are committed and failed rows remain unchanged.
   Keep the old key in the ring, resolve the reported failures, and rerun the command.
5. Retain the old key through migration and for as long as any retained backup may contain values encrypted with it.
   The command does not identify which key encrypted a row or prove that no old-key ciphertext remains; do not treat its report as proof that the old key can be discarded.

If you are rotating from the local single-key fallback, first configure a key ring that includes the existing local key and the new key.
Do not replace or delete the local key before the rotation succeeds and backup-retention needs are met.

The Python API also exposes [`DatasetAPI.rotate_storage_secrets`][whombat.api.datasets.DatasetAPI.rotate_storage_secrets] for maintenance scripts.
The caller owns the transaction and must commit successful rotations.
