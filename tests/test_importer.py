import pytest
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from hypercard.importer import AnkiImporter
from hypercard.db import init_db, Deck, Note, Card, get_session_local


@pytest.fixture
def temporary_hypercard_db(monkeypatch, tmp_path):
    """
    Fixture to create a temporary HyperCard database for an import test.
    It patches the DB path and ensures singletons are re-created.
    """
    temp_db_path = tmp_path / "hypercard_test.db"

    monkeypatch.setattr("hypercard.db.DB_PATH", str(temp_db_path))
    monkeypatch.setattr("hypercard.db.DB_DIR", str(tmp_path))
    monkeypatch.setattr("hypercard.db._engine", None)
    monkeypatch.setattr("hypercard.db._SessionLocal", None)

    # The importer calls init_db, which will create the DB at the temp path

    yield temp_db_path # provide the path to the test


def test_anki_importer_full_process(anki_apkg_fixture, temporary_hypercard_db):
    """
    Tests the full import process from .apkg to HyperCard database.
    """
    # Path to the dummy .apkg file created by the fixture
    apkg_path = anki_apkg_fixture

    # First, initialize the temporary database to create the schema.
    # This is what the CLI would do.
    init_db()

    # --- Run the import process ---
    with AnkiImporter(str(apkg_path)) as importer:
        importer.translate_and_import()

    # --- Verify the results in the HyperCard database ---
    Session = get_session_local()
    session = Session()

    # 1. Verify Decks
    decks = session.query(Deck).all()
    assert len(decks) == 2
    deck_names = {d.name for d in decks}
    assert "Test Deck" in deck_names
    assert "Default" in deck_names

    # 2. Verify Notes
    notes = session.query(Note).all()
    assert len(notes) == 2

    note1 = session.query(Note).filter_by(guid="test_guid_1").one()
    assert note1.fields == {"Front": "Q1", "Back": "A1"}
    assert note1.tags == "tag1"

    note2 = session.query(Note).filter_by(guid="test_guid_2").one()
    assert note2.fields == {"Front": "Q2", "Back": "A2"}
    assert note2.tags == "tag2"

    # 3. Verify Cards
    cards = session.query(Card).all()
    assert len(cards) == 2

    # Card 1 (review card) - check it's in the 'Test Deck'
    card1 = session.query(Card).join(Note).filter(Note.guid == "test_guid_1").one()
    assert card1.note == note1
    assert card1.deck.name == "Test Deck"
    assert card1.due == 123
    assert card1.interval == 21
    assert card1.ease_factor == 2.5
    assert card1.reps == 1

    # Card 2 (new card) - also in 'Test Deck'
    card2 = session.query(Card).join(Note).filter(Note.guid == "test_guid_2").one()
    assert card2.note == note2
    assert card2.deck.name == "Test Deck"
    import time
    assert time.time() - card2.due < 10 # Allow a bit more time for test execution
    assert card2.interval == 0
    assert card2.ease_factor == 0.0
    assert card2.reps == 0

    session.close()
