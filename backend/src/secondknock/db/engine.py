"""Connections to Postgres. The API and the worker both start here."""

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

# Stop a forgotten transaction from holding a row lock for ever. Never keep a transaction
# open during a courier call: that can take more than a minute.
_SERVER_SETTINGS = {
    "statement_timeout": "30s",
    "idle_in_transaction_session_timeout": "60s",
    "timezone": "UTC",
}


def create_engine(url: str) -> AsyncEngine:
    return create_async_engine(
        url,
        # SQLAlchemy puts the values of a failed statement in its error text, and those
        # values can be an address or a customer's message.
        hide_parameters=True,
        pool_pre_ping=True,
        connect_args={"server_settings": _SERVER_SETTINGS},
    )


def session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)
