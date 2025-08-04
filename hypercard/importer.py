import zipfile
import sqlite3
import tempfile
import os
import json
from pathlib import Path
from typing import Dict, Any, List
import time

from .db import get_session_local, Deck, Note, Card


class AnkiImporter:
    """
    Handles the import of an Anki .apkg file.

    This class unpacks the .apkg file, connects to the Anki SQLite database,
    and provides methods to extract the raw data for decks, notes, and cards.
    """

    def __init__(self, apkg_path: str):
        self.apkg_path = Path(apkg_path)
        if not self.apkg_path.exists():
            raise FileNotFoundError(f"File not found: {self.apkg_path}")

        self.temp_dir = tempfile.TemporaryDirectory()
        self.anki_db_path: Path | None = None
        self.anki_conn: sqlite3.Connection | None = None

    def __enter__(self):
        """Context manager to handle setup and teardown."""
        self._unzip_apkg()
        self._connect_to_anki_db()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Closes the database connection and cleans up the temp directory."""
        if self.anki_conn:
            self.anki_conn.close()
        self.temp_dir.cleanup()

    def _unzip_apkg(self):
        """Extracts the .apkg file to a temporary directory."""
        with zipfile.ZipFile(self.apkg_path, 'r') as zip_ref:
            zip_ref.extractall(self.temp_dir.name)

        # Find the main database file (e.g., collection.anki21)
        for file in os.listdir(self.temp_dir.name):
            if file.endswith((".anki2", ".anki21")):
                self.anki_db_path = Path(self.temp_dir.name) / file
                return
        raise FileNotFoundError("Could not find Anki database file in the archive.")

    def _connect_to_anki_db(self):
        """Connects to the extracted Anki SQLite database."""
        if not self.anki_db_path:
            raise ValueError("Anki database path not set. Call _unzip_apkg first.")

        self.anki_conn = sqlite3.connect(self.anki_db_path)
        # Use Row factory to access columns by name
        self.anki_conn.row_factory = sqlite3.Row

    def get_decks_data(self) -> Dict[str, Any]:
        """
        Fetches deck information from the 'col' table.
        Anki stores deck metadata as a JSON blob in a single row.
        """
        if not self.anki_conn:
            raise ConnectionError("Not connected to Anki database.")

        cursor = self.anki_conn.cursor()
        cursor.execute("SELECT decks FROM col")
        result = cursor.fetchone()
        if result:
            return json.loads(result['decks'])
        return {}

    def get_notes_data(self) -> List[sqlite3.Row]:
        """Fetches all notes from the 'notes' table."""
        if not self.anki_conn:
            raise ConnectionError("Not connected to Anki database.")

        cursor = self.anki_conn.cursor()
        cursor.execute("SELECT * FROM notes")
        return cursor.fetchall()

    def get_cards_data(self) -> List[sqlite3.Row]:
        """Fetches all cards from the 'cards' table."""
        if not self.anki_conn:
            raise ConnectionError("Not connected to Anki database.")

        cursor = self.anki_conn.cursor()
        cursor.execute("SELECT * FROM cards")
        return cursor.fetchall()

    def get_models_data(self) -> Dict[str, Any]:
        """
        Fetches model information from the 'col' table.
        Anki stores model metadata as a JSON blob in a single row.
        """
        if not self.anki_conn:
            raise ConnectionError("Not connected to Anki database.")

        cursor = self.anki_conn.cursor()
        cursor.execute("SELECT models FROM col")
        result = cursor.fetchone()
        if result:
            return json.loads(result['models'])
        return {}

    def translate_and_import(self):
        """
        Performs the full ETL process:
        1. Extracts data from the Anki database.
        2. Translates it to the HyperCard schema.
        3. Loads it into the HyperCard database.
        """
        SessionLocal = get_session_local()
        db_session = SessionLocal()
        try:
            # 1. Extract
            anki_decks = self.get_decks_data()
            anki_models = self.get_models_data()
            anki_notes = self.get_notes_data()
            anki_cards = self.get_cards_data()

            # 2. Translate

            # Decks
            deck_map = {}  # anki_id -> hypercard_deck_object
            for anki_id, anki_deck_data in anki_decks.items():
                deck = Deck(name=anki_deck_data['name'])
                db_session.add(deck)
                deck_map[int(anki_id)] = deck

            # Notes
            note_map = {}  # anki_id -> hypercard_note_object
            for anki_note_data in anki_notes:
                model = anki_models[str(anki_note_data['mid'])]
                field_names = [f['name'] for f in model['flds']]
                field_values = anki_note_data['flds'].split('\x1f')
                fields_json = dict(zip(field_names, field_values))

                note = Note(
                    guid=anki_note_data['guid'],
                    fields=fields_json,
                    tags=anki_note_data['tags'].strip()
                )
                db_session.add(note)
                note_map[anki_note_data['id']] = note

            # Cards
            today_ts = int(time.time())

            for anki_card_data in anki_cards:
                # Anki's 'due' for new cards is not a date, but an order.
                # We'll set their due date to today to make them reviewable.
                # Anki's `type`: 0=new, 1=learning, 2=review, 3=relearning
                due_date = anki_card_data['due']
                if anki_card_data['type'] == 0:  # new card
                    due_date = today_ts

                note_obj = note_map.get(anki_card_data['nid'])
                deck_obj = deck_map.get(anki_card_data['did'])

                if not note_obj or not deck_obj:
                    # This can happen with filtered decks or other edge cases.
                    # For now, we simply skip these cards.
                    continue

                card = Card(
                    note=note_obj,
                    deck=deck_obj,
                    due=due_date,
                    interval=anki_card_data['ivl'],
                    # Anki's ease factor is in permille (e.g., 2500 -> 2.5)
                    ease_factor=anki_card_data['factor'] / 1000.0,
                    reps=anki_card_data['reps']
                )
                db_session.add(card)

            # 3. Load
            db_session.commit()
            print("Import successful!")

        except Exception as e:
            db_session.rollback()
            print(f"An error occurred during import: {e}")
            raise
        finally:
            db_session.close()
