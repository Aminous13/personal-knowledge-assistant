from alembic import context

from app.db import database_engine
from app.db.models import Base
from pathlib import Path


def run(connection):
    context.configure(connection=connection, target_metadata=Base.metadata, transactional_ddl=True)
    with context.begin_transaction():
        context.run_migrations()


configured_connection = context.config.attributes.get("connection")
if configured_connection is not None:
    run(configured_connection)
elif context.is_offline_mode():
    context.configure(url=context.config.get_main_option("sqlalchemy.url"), target_metadata=Base.metadata,
                      literal_binds=True, transactional_ddl=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    url = context.config.get_main_option("sqlalchemy.url")
    engine = database_engine(Path(url.removeprefix("sqlite:///")))
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            run(connection)
    finally:
        engine.dispose()
