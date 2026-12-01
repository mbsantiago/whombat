import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import URL, Connection, Engine, engine_from_config
from sqlalchemy.ext.asyncio import async_engine_from_config

from whombat import models
from whombat.system import get_settings
from whombat.system.database import get_database_url

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    try:
        fileConfig(config.config_file_name, disable_existing_loggers=False)
    except KeyError:
        # Ignore KeyError as it is raised when the config file does not contain
        pass

# add your model's MetaData object here
target_metadata = models.Base.metadata


# Check if we should run migrations asynchronously
should_run_async = config.attributes.get("should_run_async", True)


def get_url() -> URL:
    """Get database URL."""
    if "db_url" in config.attributes:
        return config.attributes["db_url"]

    settings = get_settings()
    db_url = get_database_url(settings)
    return db_url


def get_configurations() -> dict:
    """Get Alembic configurations."""
    configuration = config.get_section(config.config_ini_section)
    if configuration is None:
        raise RuntimeError("No alembic configuration found")
    configuration["sqlalchemy.url"] = get_url()  # type: ignore
    return configuration


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL and not an Engine,
    though an Engine is acceptable here as well.  By skipping the Engine
    creation we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the script
    output.
    """
    url = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_in_context(connection: Connection) -> None:
    """Run Alembic using the supplied connection and transaction."""
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_sqlite_migrations(connection: Connection) -> None:
    """Run SQLite migrations atomically when this function owns the transaction."""
    owns_transaction = not connection.in_transaction()
    foreign_keys_enabled = False
    if owns_transaction:
        foreign_keys_enabled = connection.exec_driver_sql(
            "PRAGMA foreign_keys"
        ).scalar_one()
        if foreign_keys_enabled:
            connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
        connection.commit()

    try:
        if owns_transaction:
            with connection.begin():
                dbapi_connection = connection.connection.driver_connection
                if not getattr(dbapi_connection, "in_transaction", False):
                    # Standard SQLite connections defer BEGIN until the first write.
                    connection.exec_driver_sql("BEGIN")
                run_migrations_in_context(connection)
                violation = connection.exec_driver_sql(
                    "PRAGMA foreign_key_check"
                ).first()
                if violation is not None:
                    raise ValueError(
                        f"SQLite migration foreign key check failed: {violation}"
                    )
            return

        run_migrations_in_context(connection)
    finally:
        if owns_transaction and foreign_keys_enabled:
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            connection.commit()


def do_run_migrations(connection: Connection) -> None:
    """Apply migrations using the database's transaction rules."""
    if connection.dialect.name == "sqlite":
        run_sqlite_migrations(connection)
        return

    run_migrations_in_context(connection)


def run_migrations() -> None:
    """Run migrations synchronously."""
    connectable = config.attributes.get("connection", None)
    if connectable is not None:
        if not isinstance(connectable, Engine):
            do_run_migrations(connectable)
            return

        with connectable.connect() as connection:
            do_run_migrations(connection)
            return

    configuration = get_configurations()

    connectable = engine_from_config(
        configuration,
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        do_run_migrations(connection)

    connectable.dispose()


async def run_async_migrations() -> None:
    """Run migrations asynchronously."""
    configuration = get_configurations()

    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    if should_run_async:
        asyncio.run(run_async_migrations())
        return

    run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
