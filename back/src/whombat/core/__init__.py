"""Core functions for Whombat.

This module contains the core functions for Whombat. These functions are
responsible for the core functionality of the app but do not create
or modify any database objects.
"""

from whombat.core.storages import (
    build_storage,
    build_storage_with_encrypted_secrets,
)

__all__ = ["build_storage", "build_storage_with_encrypted_secrets"]
