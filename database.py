import sqlite3
import os
import logging

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# 1. Database Configuration
# ---------------------------------------------------------------------------

# Path to the SQLite database file
DB_DIR = os.path.join(os.path.dirname(__file__), "database")
DB_PATH = os.path.join(DB_DIR, "chats.db")


def get_connection():
    """Creates and returns a connection to the SQLite database."""
    conn = sqlite3.connect(DB_PATH)
    # This makes rows behave like dictionaries (e.g., row["title"])
    conn.row_factory = sqlite3.Row
    return conn


# ---------------------------------------------------------------------------
# 2. Table Creation
# ---------------------------------------------------------------------------

def init_db():
    """
    Creates the database directory and tables if they don't exist.
    Call this once when the app starts.
    """
    # Create the /database directory if it doesn't exist
    os.makedirs(DB_DIR, exist_ok=True)

    conn = get_connection()
    cursor = conn.cursor()

    # Create the 'conversations' table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS conversations (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            title       TEXT    NOT NULL,
            created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
        )
    """)

    # Create the 'messages' table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id INTEGER NOT NULL,
            role            TEXT    NOT NULL,
            content         TEXT    NOT NULL,
            timestamp       TEXT    NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
        )
    """)

    conn.commit()
    conn.close()
    logger.info(f"Database initialized at: {DB_PATH}")


# ---------------------------------------------------------------------------
# 3. Conversation Functions
# ---------------------------------------------------------------------------

def create_conversation(title):
    """
    Creates a new conversation with the given title.
    Returns the ID of the newly created conversation.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO conversations (title) VALUES (?)",
        (title,)
    )
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()
    logger.info(f"Created new conversation with ID: {new_id}, Title: '{title}'")
    return new_id


def get_all_conversations():
    """
    Returns a list of all conversations, newest first.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM conversations ORDER BY created_at DESC")
    rows = cursor.fetchall()
    conn.close()
    # Convert Row objects to plain dictionaries
    return [dict(row) for row in rows]


def delete_conversation(conversation_id):
    """
    Deletes a conversation and all its messages by ID.
    Returns True if a row was deleted, False if the ID was not found.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
    conn.commit()
    deleted = cursor.rowcount > 0
    conn.close()
    if deleted:
        logger.info(f"Deleted conversation ID: {conversation_id}")
    else:
        logger.warning(f"Conversation ID {conversation_id} not found for deletion.")
    return deleted


# ---------------------------------------------------------------------------
# 4. Message Functions
# ---------------------------------------------------------------------------

def save_message(conversation_id, role, content):
    """
    Saves a single message (user or model) to the database.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO messages (conversation_id, role, content) VALUES (?, ?, ?)",
        (conversation_id, role, content)
    )
    conn.commit()
    conn.close()


def get_messages_by_conversation(conversation_id):
    """
    Returns all messages for a given conversation ID, in chronological order.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM messages WHERE conversation_id = ? ORDER BY timestamp ASC",
        (conversation_id,)
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]
