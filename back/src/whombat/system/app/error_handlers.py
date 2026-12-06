from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from whombat import exceptions
from whombat.core.db import exceptions as db_exceptions
from whombat.system.settings import Settings

__all__ = ["add_error_handlers"]


async def request_validation_error_handler(_, exc: RequestValidationError):
    """Return validation details without echoing request values.

    FastAPI's default 422 response includes each error's input. That can expose
    credentials when a dataset storage request contains invalid secrets.
    """
    errors = [
        {
            key: value
            for key, value in error.items()
            if key not in {"input", "ctx"}
        }
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={"detail": jsonable_encoder(errors)},
    )


async def not_found_error_handler(_, exc: exceptions.NotFoundError):
    """Handle not found errors.

    Parameters
    ----------
    _ : Request
        The request that caused the exception (unused).
    exc : exceptions.NotFoundError
        The exception that was raised.

    Returns
    -------
    JSONResponse
        A JSON response with a 404 status code and an error message.
    """
    return JSONResponse(
        status_code=404,
        content={
            "error_type": "NotFoundError",
            "message": str(exc),
        },
    )


async def duplicate_object_error_handler(
    _, exc: db_exceptions.DuplicateObjectError
):
    """Handle duplicate object errors.

    Parameters
    ----------
    _ : Request
        The request that caused the exception (unused).
    exc : db_exceptions.DuplicateObjectError
        The exception that was raised.

    Returns
    -------
    JSONResponse
        A JSON response with a 409 status code and an error message.
    """
    return JSONResponse(
        status_code=409,
        content={
            "error_type": "DuplicateObjectError",
            "message": str(exc),
        },
    )


async def data_integrity_error_handler(
    _,
    exc: db_exceptions.DataIntegrityError,
):
    """Handle data integrity errors.

    Parameters
    ----------
    _ : Request
        The request that caused the exception (unused).
    exc : db_exceptions.DataIntegrityError
        The exception that was raised.

    Returns
    -------
    JSONResponse
        A JSON response with a 409 status code and an error message.
    """
    return JSONResponse(
        status_code=409,
        content={
            "error_type": "DataIntegrityError",
            "message": str(exc),
        },
    )


async def data_format_error_handler(
    _,
    exc: exceptions.DataFormatError,
):
    """Handle data format errors.

    Parameters
    ----------
    _ : Request
        The request that caused the exception (unused).
    exc : exceptions.DataFormatError
        The exception that was raised.

    Returns
    -------
    JSONResponse
        A JSON response with a 400 status code and an error message.
    """
    return JSONResponse(
        status_code=400,
        content={
            "error_type": "DataFormatError",
            "message": str(exc),
            "format": exc.format,
            "name": exc.name,
            "details": exc.details,
        },
    )


def add_error_handlers(app: FastAPI, settings: Settings):
    """Add error handlers to the FastAPI application.

    Parameters
    ----------
    app : FastAPI
        The FastAPI application instance.
    settings : Settings
        The application settings.
    """
    app.exception_handler(RequestValidationError)(
        request_validation_error_handler
    )
    app.exception_handler(exceptions.NotFoundError)(not_found_error_handler)
    app.exception_handler(db_exceptions.DuplicateObjectError)(
        duplicate_object_error_handler
    )
    app.exception_handler(db_exceptions.DataIntegrityError)(
        data_integrity_error_handler
    )
    app.exception_handler(exceptions.DataFormatError)(
        data_format_error_handler
    )
