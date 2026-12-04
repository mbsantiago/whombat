"""Function to initialize the database."""

import logging
import sqlite3
from contextlib import asynccontextmanager
from enum import Enum
from pathlib import Path
from typing import AsyncGenerator

from alembic import script
from alembic.command import stamp, upgrade
from alembic.config import Config
from alembic.runtime import migration
from sqlalchemy import Connection, Engine, create_engine, event
from sqlalchemy.engine import URL, make_url
from sqlalchemy.engine.interfaces import DBAPIConnection
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from whombat import models
from whombat.system.settings import Settings

logger = logging.getLogger("whombat.database")

__all__ = [
    "create_async_db_engine",
    "create_db",
    "create_or_update_db",
    "create_async_db_engine",
    "create_sync_db_engine",
    "get_database_url",
    "get_db_state",
    "init_database",
    "get_async_session",
    "models",
    "run_migrations",
    "validate_database_url",
]


class DatabaseState(int, Enum):
    """The state of the database."""

    OK = 0
    NEEDS_MIGRATION = 1
    NEEDS_CREATION = 2
    CANNOT_CONNECT = 3
    UNKNOWN = 4


MIGRATIONS_PATH = Path(__file__).parent.parent / "migrations" / "versions"


def validate_database_url(database_url: URL, is_async: bool = False) -> URL:
    """Validate the database url.

    Parameters
    ----------
    database_url : str
        The url to the database. Defaults to `sqlite://`. See
        https://docs.sqlalchemy.org/en/14/core/engines.html#database-urls for
        more information on the format.
    async : bool
        Whether the database should be accessed asynchronously. Defaults to
        `False`.

    Returns
    -------
    str
        The validated database url.
    """
    backend = database_url.get_backend_name()
    if backend == "sqlite":
        if is_async:
            return database_url.set(drivername="sqlite+aiosqlite")
        return database_url.set(drivername="sqlite")

    if backend == "postgresql":
        if is_async:
            return database_url.set(drivername="postgresql+asyncpg")
        return database_url.set(drivername="postgresql+psycopg2")

    return database_url


def get_database_url(
    settings: Settings,
    is_async: bool = True,
) -> URL:
    """Get the database url.

    Parameters
    ----------
    settings : Settings
        The settings for the application.
    async : bool
        Whether the database should be accessed asynchronously. Defaults to
        `False`.

    Returns
    -------
    URL
        The database url.
    """
    db_url = settings.db_url

    if settings.dev and db_url is None:
        db_url = (
            "sqlite+aiosqlite:///whombat.db"
            if is_async
            else "sqlite:///whombat.db"
        )

    if db_url:
        return make_url(db_url)

    url = URL.create(
        drivername=settings.db_dialect,
        username=settings.db_username,
        password=settings.db_password,
        host=settings.db_host,
        port=settings.db_port,
        database=settings.db_name,
    )

    return validate_database_url(url, is_async=is_async)


def create_async_db_engine(
    database_url: str | URL, *, transactional_sqlite: bool = True
) -> AsyncEngine:
    """Create the database engine.

    Parameters
    ----------
    database_url : str
        The url to the database. Defaults to `sqlite+aiosqlite://`. See
        https://docs.sqlalchemy.org/en/14/core/engines.html#database-urls for
        more information on the format.

    Notes
    -----
    If using sqlite, you need to install the `aiosqlite` package and
    include `+aiosqlite` in the url to support asynchronous operations.

    Returns
    -------
    AsyncEngine
        The database engine.
    """
    if not isinstance(database_url, URL):
        database_url = make_url(database_url)

    database_url = validate_database_url(database_url, is_async=True)
    engine = create_async_engine(database_url)
    if database_url.get_backend_name() == "sqlite" and transactional_sqlite:
        # SQLite's legacy transaction mode starts a SAVEPOINT without BEGIN
        # when the first write occurs inside a nested transaction.
        @event.listens_for(engine.sync_engine, "connect")
        def disable_driver_begin(dbapi_connection, _):
            dbapi_connection.isolation_level = None

        @event.listens_for(engine.sync_engine, "begin")
        def begin_sqlite_transaction(connection):
            connection.exec_driver_sql("BEGIN")

    return engine


def create_sync_db_engine(database_url: str | URL) -> Engine:
    """Create the database engine.

    Parameters
    ----------
    database_url : str
        The url to the database. Defaults to `sqlite://`. See
        https://docs.sqlalchemy.org/en/14/core/engines.html#database-urls for
        more information on the format.

    Returns
    -------
    Engine
        The database engine.
    """
    if not isinstance(database_url, URL):
        database_url = make_url(database_url)
    database_url = validate_database_url(database_url, is_async=False)
    return create_engine(database_url)


def create_alembic_config(db_url: str | URL, is_async: bool = True) -> Config:
    """Create the Alembic configurations."""
    if not isinstance(db_url, URL):
        db_url = make_url(db_url)
    db_url = validate_database_url(db_url, is_async=is_async)

    cfg = Config()
    cfg.set_main_option("script_location", "whombat:migrations")
    cfg.set_main_option("sqlalchemy.url", db_url.render_as_string())

    # NOTE: Pass the database url to the config so that we can use it in the
    # migrations scripts.
    cfg.attributes["db_url"] = db_url
    cfg.attributes["should_run_async"] = is_async
    return cfg


def get_current_revisions(conn: Connection) -> set:
    """Check the database state."""
    context = migration.MigrationContext.configure(conn)
    return set(context.get_current_heads())


def get_db_state(conn: Connection, cfg: Config) -> DatabaseState:
    """Get the state of the database.

    Parameters
    ----------
    cfg
        The Alembic configuration.
    conn
        The database connection.

    Returns
    -------
    DatabaseState
        The state of the database.
    """
    directory = script.ScriptDirectory.from_config(cfg)
    head_rev = set(directory.get_heads())
    current_rev = get_current_revisions(conn)

    if not current_rev:
        return DatabaseState.NEEDS_CREATION

    if current_rev != head_rev:
        return DatabaseState.NEEDS_MIGRATION

    return DatabaseState.OK


def run_migrations(cfg: Config) -> None:
    """Run the database migrations."""
    upgrade(cfg, "head")


def create_db(conn: Connection, cfg: Config) -> None:
    """Create the database."""
    models.Base.metadata.create_all(conn)
    stamp(cfg, "head")


def create_or_update_db(conn: Connection, cfg: Config) -> None:
    """Create the database and tables."""
    directory = script.ScriptDirectory.from_config(cfg)
    current_revisions = get_current_revisions(conn)
    head_revisions = set(directory.get_heads())
    state = get_db_state(conn, cfg)

    logger.info(
        "Database migration state: %s (current revisions: %s; target revisions: %s)",
        state.name,
        sorted(current_revisions) or "none",
        sorted(head_revisions),
    )

    if state == DatabaseState.OK:
        logger.info("Database is up to date; no migrations required")
        return

    if state == DatabaseState.UNKNOWN:
        raise RuntimeError("Unknown database state.")

    if state == DatabaseState.NEEDS_CREATION:
        logger.info(
            "Creating database schema and stamping current migration heads"
        )
        create_db(conn, cfg)
        logger.info("New database initialized; no migration scripts required")
        return

    lower_revision = tuple(sorted(current_revisions)) or "base"
    pending_revisions = list(
        directory.iterate_revisions("head", lower_revision)
    )
    migration_names = [
        f"{revision.revision} ({revision.doc or 'no description'})"
        for revision in reversed(pending_revisions)
    ]
    logger.info(
        "Running %d migration(s): %s", len(migration_names), migration_names
    )
    run_migrations(cfg)
    logger.info(
        "Database migrations completed; current revisions: %s",
        sorted(head_revisions),
    )


@asynccontextmanager
async def get_async_session(
    engine: AsyncEngine,
) -> AsyncGenerator[AsyncSession, None]:
    """Get a session to the database asynchronously."""
    async_session_maker = async_sessionmaker(engine, expire_on_commit=False)
    async with async_session_maker() as session:
        yield session


def is_sqlite(dbapi_connection: DBAPIConnection) -> bool:
    if isinstance(dbapi_connection, sqlite3.Connection):
        return True
    dbapi = getattr(dbapi_connection, "dbapi", None)
    return dbapi is not None and hasattr(dbapi, "sqlite_version")


@event.listens_for(Engine, "connect")
def enable_foreign_key_support_sqlite(dbapi_connection: DBAPIConnection, _):
    if not is_sqlite(dbapi_connection):
        return

    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


async def init_database(settings: Settings) -> None:
    """Create the database and tables on startup."""
    db_url = get_database_url(settings)
    # Alembic may open a second connection to stamp the new schema.
    engine = create_async_db_engine(db_url, transactional_sqlite=False)

    async with engine.begin() as conn:
        cfg = create_alembic_config(db_url, is_async=False)
        await conn.run_sync(create_or_update_db, cfg)
