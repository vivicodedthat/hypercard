import pytest
import os
from sqlalchemy import inspect

from hypercard.db import init_db, get_engine


def test_init_db_creates_database_and_tables(monkeypatch, tmp_path):
    """
    Tests that init_db creates the database file and the expected tables
    in a temporary location.
    """
    # Define temporary paths for the database directory and file
    temp_db_dir = tmp_path / "db"
    temp_db_path = temp_db_dir / "test.db"

    # Monkeypatch the global path variables in the db module.
    # This must be done before get_engine() or init_db() is called.
    monkeypatch.setattr("hypercard.db.DB_DIR", str(temp_db_dir))
    monkeypatch.setattr("hypercard.db.DB_PATH", str(temp_db_path))

    # We also need to reset the internal singletons to None so they
    # are re-created with the patched paths.
    monkeypatch.setattr("hypercard.db._engine", None)
    monkeypatch.setattr("hypercard.db._SessionLocal", None)

    # Assert that the database file does not exist initially
    assert not os.path.exists(temp_db_path)

    # Run the function to initialize the database
    init_db()

    # Assert that the database file now exists
    assert os.path.exists(temp_db_path)

    # Get the engine (which will now be using the temp path) and inspect it
    engine = get_engine()
    inspector = inspect(engine)
    tables = inspector.get_table_names()

    # Assert that all expected tables have been created
    assert "decks" in tables
    assert "notes" in tables
    assert "cards" in tables
