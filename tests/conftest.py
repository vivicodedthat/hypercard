import pytest
import zipfile
import sqlite3
import json
import time
from pathlib import Path

@pytest.fixture(scope="session")
def anki_apkg_fixture(tmp_path_factory):
    """
    Creates a temporary, valid .apkg file for testing the importer.

    This fixture generates a sqlite database with a minimal Anki collection
    and zips it into an .apkg file.
    """
    tmp_dir = tmp_path_factory.mktemp("anki_deck")
    db_path = tmp_dir / "collection.anki21"
    apkg_path = tmp_dir / "test_deck.apkg"

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Create Anki's schema (simplified for tests)
    cursor.execute("CREATE TABLE col (id INTEGER PRIMARY KEY, models TEXT, decks TEXT)")
    cursor.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, guid TEXT, mid INTEGER, flds TEXT, tags TEXT)")
    cursor.execute("CREATE TABLE cards (id INTEGER PRIMARY KEY, nid INTEGER, did INTEGER, due INTEGER, ivl INTEGER, factor INTEGER, reps INTEGER, type INTEGER, queue INTEGER)")

    # --- Populate with test data ---

    # 1. Collection (`col`) table (Decks and Models)
    decks = {
        "1": {"id": 1, "name": "Default", "usn": -1},
        "1600000000000": {"id": 1600000000000, "name": "Test Deck", "usn": -1}
    }
    models = {
        "1600000000001": {
            "id": 1600000000001,
            "name": "Basic",
            "flds": [{"name": "Front"}, {"name": "Back"}],
            "tmpls": [{"name": "Card 1", "qfmt": "{{Front}}", "afmt": "{{FrontSide}}\n\n<hr id=answer>\n\n{{Back}}"}],
        }
    }
    cursor.execute("INSERT INTO col (id, models, decks) VALUES (?, ?, ?)",
                   (1, json.dumps(models), json.dumps(decks)))

    # 2. Notes table
    # Note 1: Q1/A1
    cursor.execute("INSERT INTO notes (id, guid, mid, flds, tags) VALUES (?, ?, ?, ?, ?)",
                   (1600000000101, "test_guid_1", 1600000000001, "Q1\x1fA1", " tag1 "))
    # Note 2: Q2/A2
    cursor.execute("INSERT INTO notes (id, guid, mid, flds, tags) VALUES (?, ?, ?, ?, ?)",
                   (1600000000102, "test_guid_2", 1600000000001, "Q2\x1fA2", " tag2 "))

    # 3. Cards table
    # Card 1 for Note 1
    cursor.execute("INSERT INTO cards (id, nid, did, due, ivl, factor, reps, type, queue) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                   (1600000000201, 1600000000101, 1600000000000, 123, 21, 2500, 1, 2, 2)) # Review card, in Test Deck
    # Card 2 for Note 2 (new card)
    cursor.execute("INSERT INTO cards (id, nid, did, due, ivl, factor, reps, type, queue) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                   (1600000000202, 1600000000102, 1600000000000, 1, 0, 0, 0, 0, 0)) # New card, in Test Deck

    conn.commit()
    conn.close()

    # Zip the database into an .apkg file
    with zipfile.ZipFile(apkg_path, 'w') as zf:
        zf.write(db_path, arcname="collection.anki21")

    return apkg_path
