import os
from sqlalchemy import (
    create_engine,
    Column,
    Integer,
    String,
    Text,
    Float,
    ForeignKey,
    JSON,
    Engine,
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from typing import Optional

# Define the database file path
# For now, let's place it in the user's home directory under a .hypercard folder
DB_DIR = os.path.expanduser("~/.hypercard")
DB_PATH = os.path.join(DB_DIR, "hypercard.db")

_engine: Optional[Engine] = None
_SessionLocal: Optional[sessionmaker] = None

def get_engine() -> Engine:
    """
    Returns a singleton SQLAlchemy Engine instance.
    Creates the database directory if it doesn't exist.
    """
    global _engine
    if _engine is None:
        # Ensure the parent directory for the database exists
        os.makedirs(DB_DIR, exist_ok=True)
        _engine = create_engine(f"sqlite:///{DB_PATH}")
    return _engine

def get_session_local() -> sessionmaker:
    """
    Returns a singleton sessionmaker class.
    """
    global _SessionLocal
    if _SessionLocal is None:
        engine = get_engine()
        _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return _SessionLocal

# Create a base class for our models
Base = declarative_base()


# Define the database models
class Deck(Base):
    __tablename__ = "decks"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)

    cards = relationship("Card", back_populates="deck")


class Note(Base):
    __tablename__ = "notes"
    id = Column(Integer, primary_key=True, index=True)
    guid = Column(String, unique=True, nullable=False)
    fields = Column(JSON, nullable=False)
    tags = Column(Text) # Storing tags as a comma-separated string

    cards = relationship("Card", back_populates="note")


class Card(Base):
    __tablename__ = "cards"
    id = Column(Integer, primary_key=True, index=True)
    note_id = Column(Integer, ForeignKey("notes.id"), nullable=False)
    deck_id = Column(Integer, ForeignKey("decks.id"), nullable=False)

    # Scheduling properties
    due = Column(Integer, nullable=False)  # Timestamp for next review
    interval = Column(Integer, default=0) # In days
    ease_factor = Column(Float, default=2.5)
    reps = Column(Integer, default=0)

    note = relationship("Note", back_populates="cards")
    deck = relationship("Deck", back_populates="cards")


def init_db():
    """
    Initializes the database. Creates all tables if they don't exist.
    """
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    print(f"Database initialized at {DB_PATH}")

# Helper to get a db session
def get_db():
    SessionLocal = get_session_local()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
