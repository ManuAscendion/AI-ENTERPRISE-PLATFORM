"""
alembic/env.py
"""
import os
from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Import all models so Alembic can auto-generate migrations
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from backend.core.database import Base
target_metadata = Base.metadata

# Override sqlalchemy.url from environment variable if available
database_url_sync = os.environ.get("DATABASE_URL_SYNC", "")
if database_url_sync:
    config.set_main_option("sqlalchemy.url", database_url_sync)


def run_migrations_offline():
    url = config.get_main_option("sqlalchemy.url")
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    connectable = engine_from_config(
        config.get_section(config.config_ini_section),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
