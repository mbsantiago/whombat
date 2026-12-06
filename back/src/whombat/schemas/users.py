"""Schemas for User objects."""

import datetime
import uuid
from typing import Optional

from fastapi_users import schemas
from pydantic import ConfigDict, EmailStr, field_validator, model_validator

from whombat.schemas.base import BaseSchema


class SimpleUser(BaseSchema):
    """Schema for User objects returned to the user."""

    id: uuid.UUID
    username: str
    email: EmailStr | None = None
    name: str | None = None
    is_active: bool | None = False
    is_superuser: bool | None = False
    is_verified: bool | None = False


class User(schemas.BaseUser[uuid.UUID]):
    """Schema for User objects returned to the user."""

    username: str
    name: Optional[str] = None
    created_on: datetime.datetime


class UserCreate(schemas.BaseUserCreate):
    """Schema for User objects created by the user."""

    username: str
    name: str | None = None


class UserUpdate(schemas.BaseUserUpdate):
    """Schema for User objects updated by the user."""

    username: str | None = None
    name: str | None = None


class AdminUserCreate(UserCreate):
    """Validated request for creating an account from admin routes."""

    model_config = ConfigDict(extra="forbid")

    password_confirm: str

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, password: str) -> str:
        """Require the account password to meet Whombat's password guidance."""
        return _validate_admin_password(password)

    @model_validator(mode="after")
    def validate_creation_request(self):
        """Require matching passwords and active, non-admin defaults."""
        if self.password != self.password_confirm:
            raise ValueError("Passwords do not match.")
        if (
            self.is_active is not True
            or self.is_superuser is not False
            or self.is_verified is not False
        ):
            raise ValueError(
                "Admin-created accounts must be active, non-admin, and unverified."
            )
        return self


class AdminUserPasswordUpdate(UserUpdate):
    """Validated request for replacing an account password."""

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def validate_only_password(self):
        """Require a strong password and reject unrelated update fields."""
        if self.model_fields_set != {"password"} or self.password is None:
            raise ValueError("Only the password field is accepted.")
        _validate_admin_password(self.password)
        return self


class AdminUserStatusUpdate(UserUpdate):
    """Validated request for changing account activation status."""

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def validate_only_status(self):
        """Require an activation value and reject unrelated fields."""
        if self.model_fields_set != {"is_active"} or self.is_active is None:
            raise ValueError("Only the is_active field is accepted.")
        return self


class AdminUserAdminUpdate(UserUpdate):
    """Validated request for changing administrator status."""

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def validate_only_administrator_status(self):
        """Require administrator status and reject unrelated fields."""
        if (
            self.model_fields_set != {"is_superuser"}
            or self.is_superuser is None
        ):
            raise ValueError("Only the is_superuser field is accepted.")
        return self


def _validate_admin_password(password: str) -> str:
    """Require a minimum length, a number, and a letter.

    Parameters
    ----------
    password
        The password to validate.

    Returns
    -------
    str
        The validated password.

    Raises
    ------
    ValueError
        If the password does not meet Whombat's password guidance.
    """
    if (
        len(password) < 8
        or not any(character.isdigit() for character in password)
        or not any(character.isalpha() for character in password)
    ):
        raise ValueError(
            "Password must be at least 8 characters and include a number and a letter."
        )
    return password
