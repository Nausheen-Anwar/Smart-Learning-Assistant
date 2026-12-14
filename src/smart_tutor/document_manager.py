
import sqlite3
import uuid
from pathlib import Path
from datetime import datetime


# -----------------------------------------
# DATABASE LOCATION
# -----------------------------------------

ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DATABASE_FILE = DATA_DIR / "smart_tutor.db"


# -----------------------------------------
# DATABASE CONNECTION
# -----------------------------------------

def get_connection():

    connection = sqlite3.connect(DATABASE_FILE)

    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")

    return connection


# -----------------------------------------
# CREATE DATABASE TABLES
# -----------------------------------------

def initialize_database():

    with get_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS documents (

                id TEXT PRIMARY KEY,

                name TEXT NOT NULL,

                extension TEXT,

                content BLOB NOT NULL,

                uploaded_at TEXT NOT NULL

            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS selected_documents (

                document_id TEXT PRIMARY KEY,

                FOREIGN KEY (document_id)
                REFERENCES documents(id)
                ON DELETE CASCADE

            )
        """)


# Create tables automatically when imported
initialize_database()


# -----------------------------------------
# STORED DOCUMENT OBJECT
# -----------------------------------------

class StoredDocument:

    def __init__(self, name, content):

        self.name = name
        self._content = bytes(content)

    def getvalue(self):

        return self._content

    def read(self):

        return self._content

    def seek(self, position):

        return 0


# -----------------------------------------
# SAVE UPLOADED DOCUMENTS
# -----------------------------------------

def save_uploaded_files(uploaded_files):

    saved_count = 0

    with get_connection() as connection:

        for uploaded_file in uploaded_files:

            if uploaded_file is None:
                continue

            file_name = uploaded_file.name

            file_content = uploaded_file.getvalue()

            if not file_content:
                continue

            document_id = str(uuid.uuid4())

            extension = Path(file_name).suffix.lower()

            uploaded_at = datetime.now().isoformat(
                timespec="seconds"
            )

            connection.execute(
                """
                INSERT INTO documents (
                    id,
                    name,
                    extension,
                    content,
                    uploaded_at
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    document_id,
                    file_name,
                    extension,
                    sqlite3.Binary(file_content),
                    uploaded_at
                )
            )

            saved_count += 1

    return saved_count


# -----------------------------------------
# GET ALL SAVED DOCUMENTS
# -----------------------------------------

def get_library_documents():

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT
                id,
                name,
                extension,
                uploaded_at
            FROM documents
            ORDER BY uploaded_at DESC
            """
        ).fetchall()

    return [
        dict(row)
        for row in rows
    ]


# -----------------------------------------
# GET SELECTED DOCUMENT IDS
# -----------------------------------------

def get_active_documents():

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT document_id
            FROM selected_documents
            """
        ).fetchall()

    return [
        row["document_id"]
        for row in rows
    ]


# -----------------------------------------
# SAVE SELECTED DOCUMENTS
# -----------------------------------------

def save_active_documents(selected_ids):

    with get_connection() as connection:

        connection.execute(
            "DELETE FROM selected_documents"
        )

        for document_id in selected_ids:

            connection.execute(
                """
                INSERT OR IGNORE INTO selected_documents (
                    document_id
                )
                SELECT id
                FROM documents
                WHERE id = ?
                """,
                (document_id,)
            )


# -----------------------------------------
# LOAD SELECTED DOCUMENT FILES
# -----------------------------------------

def load_selected_documents(selected_ids):

    if not selected_ids:
        return []

    placeholders = ",".join(
        "?" for _ in selected_ids
    )

    query = f"""
        SELECT
            id,
            name,
            content
        FROM documents
        WHERE id IN ({placeholders})
    """

    with get_connection() as connection:

        rows = connection.execute(
            query,
            tuple(selected_ids)
        ).fetchall()

    documents_by_id = {
        row["id"]: StoredDocument(
            row["name"],
            row["content"]
        )
        for row in rows
    }

    # Preserve the order of selected IDs
    return [
        documents_by_id[document_id]
        for document_id in selected_ids
        if document_id in documents_by_id
    ]


# -----------------------------------------
# DELETE DOCUMENT
# -----------------------------------------

def delete_document(document_id):

    with get_connection() as connection:

        connection.execute(
            """
            DELETE FROM selected_documents
            WHERE document_id = ?
            """,
            (document_id,)
        )

        connection.execute(
            """
            DELETE FROM documents
            WHERE id = ?
            """,
            (document_id,)
        )
