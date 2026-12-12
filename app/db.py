"""
db.py — the connection to the database (PostgreSQL).

PostgreSQL is a database server. It runs in the background on this Mac
(started with: brew services start postgresql@17).

Other files use it like this:

    from app.db import new_session
    with new_session() as session:
        session.add(order)
        session.commit()
"""
import os

from sqlmodel import Session, SQLModel, create_engine

from app.config import settings

# The engines we already made, one per database address.
# Example: {"postgresql+psycopg://localhost/ekattor": <engine>}
_engines = {}


def get_engine():
    """Return the engine for settings.DATABASE_URL. Make it only the first time.

    The engine knows WHERE the database is and HOW to connect.
    We make it when it is first needed (not when Python reads this file),
    so tests can switch DATABASE_URL to the test database first.
    """
    url = settings.DATABASE_URL

    # Safety guard: while tests run (pytest sets PYTEST_CURRENT_TEST), never touch a
    # database whose name does not end in "_test". A test once undid conftest.py's
    # settings by mistake and reached the real dev database (card #27).
    if "PYTEST_CURRENT_TEST" in os.environ and not url.endswith("_test"):
        raise RuntimeError(f"A test tried to use the real database {url}. Tests may only use *_test.")

    if url not in _engines:
        _engines[url] = create_engine(url)
    return _engines[url]


def create_tables():
    """Make every table from app/models.py, if it does not exist yet."""
    import app.models  # noqa: F401  (loads the table classes, so SQLModel knows them)
    SQLModel.metadata.create_all(get_engine())


def new_session():
    """A new session: one 'conversation' with the database. Use it with 'with'."""
    return Session(get_engine())


def get_session():
    """The same, for FastAPI routes (FastAPI closes it after the request)."""
    with new_session() as session:
        yield session
