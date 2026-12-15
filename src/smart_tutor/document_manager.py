import sqlite3
import uuid

from pathlib import Path
from datetime import datetime


# -----------------------------------------
# DATABASE LOCATION
# -----------------------------------------

ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = ROOT / "data"

DATA_DIR.mkdir(
    parents=True,
    exist_ok=True
)

DATABASE_FILE = DATA_DIR / "smart_tutor.db"


# -----------------------------------------
# DATABASE CONNECTION
# -----------------------------------------

def get_connection():

    connection = sqlite3.connect(
        DATABASE_FILE
    )

    connection.row_factory = sqlite3.Row

    connection.execute(
        "PRAGMA foreign_keys = ON"
    )

    return connection


# -----------------------------------------
# DATABASE INITIALIZATION
# -----------------------------------------

def initialize_database():

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS documents (

                id TEXT PRIMARY KEY,

                name TEXT NOT NULL,

                extension TEXT,

                content BLOB NOT NULL,

                uploaded_at TEXT NOT NULL

            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS selected_documents (

                document_id TEXT PRIMARY KEY,

                FOREIGN KEY(document_id)
                REFERENCES documents(id)
                ON DELETE CASCADE

            )
        """)

        # Add transcript column to an existing database.
        # Existing records are not deleted.

        cursor.execute(
            "PRAGMA table_info(documents)"
        )

        existing_columns = [
            row["name"]
            for row in cursor.fetchall()
        ]

        if "transcript" not in existing_columns:

            cursor.execute("""
                ALTER TABLE documents
                ADD COLUMN transcript TEXT
            """)

        connection.commit()

    finally:

        connection.close()


# -----------------------------------------
# STORED DOCUMENT OBJECT
# -----------------------------------------

class StoredDocument:

    def __init__(
        self,
        name,
        content,
        transcript=None
    ):

        self.name = name

        self._content = content

        self.transcript = transcript

    def getvalue(self):

        return self._content

    def read(self):

        return self._content

    def seek(self, position):

        return None


# -----------------------------------------
# SAVE NORMAL DOCUMENTS
# -----------------------------------------

def save_uploaded_files(uploaded_files):

    connection = get_connection()

    saved_count = 0

    try:

        cursor = connection.cursor()

        for uploaded_file in uploaded_files:

            file_id = str(uuid.uuid4())

            file_name = uploaded_file.name

            extension = Path(file_name).suffix.lower()

            content = uploaded_file.getvalue()

            uploaded_at = datetime.now().isoformat(
                timespec="seconds"
            )

            cursor.execute("""
                INSERT INTO documents (
                    id,
                    name,
                    extension,
                    content,
                    uploaded_at
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                file_id,
                file_name,
                extension,
                content,
                uploaded_at
            ))

            saved_count += 1

        connection.commit()

    finally:

        connection.close()

    return saved_count


# -----------------------------------------
# SAVE VIDEO AND TRANSCRIPT
# -----------------------------------------

def save_uploaded_video(
    uploaded_video,
    transcript
):

    connection = get_connection()

    try:

        file_id = str(uuid.uuid4())

        file_name = uploaded_video.name

        extension = Path(file_name).suffix.lower()

        content = uploaded_video.getvalue()

        uploaded_at = datetime.now().isoformat(
            timespec="seconds"
        )

        connection.execute("""
            INSERT INTO documents (
                id,
                name,
                extension,
                content,
                uploaded_at,
                transcript
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            file_id,
            file_name,
            extension,
            content,
            uploaded_at,
            transcript
        ))

        connection.commit()

        return file_id

    finally:

        connection.close()


# -----------------------------------------
# GET SAVED DOCUMENTS
# -----------------------------------------

def get_library_documents():

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                id,
                name,
                extension,
                uploaded_at
            FROM documents
            ORDER BY uploaded_at DESC
        """)

        return [
            dict(row)
            for row in cursor.fetchall()
        ]

    finally:

        connection.close()


# -----------------------------------------
# GET ACTIVE DOCUMENT IDS
# -----------------------------------------

def get_active_documents():

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            SELECT document_id
            FROM selected_documents
        """)

        return [
            row["document_id"]
            for row in cursor.fetchall()
        ]

    finally:

        connection.close()


# -----------------------------------------
# SAVE ACTIVE DOCUMENT SELECTION
# -----------------------------------------

def save_active_documents(selected_ids):

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            DELETE FROM selected_documents
        """)

        for document_id in selected_ids:

            cursor.execute("""
                INSERT OR IGNORE INTO selected_documents (
                    document_id
                )
                SELECT id
                FROM documents
                WHERE id = ?
            """, (document_id,))

        connection.commit()

    finally:

        connection.close()


# -----------------------------------------
# LOAD SELECTED DOCUMENTS
# -----------------------------------------

def load_selected_documents(selected_ids):

    if not selected_ids:

        return []

    connection = get_connection()

    try:

        placeholders = ",".join(
            ["?"] * len(selected_ids)
        )

        cursor = connection.cursor()

        cursor.execute(f"""
            SELECT
                id,
                name,
                content,
                transcript
            FROM documents
            WHERE id IN ({placeholders})
        """, selected_ids)

        rows = cursor.fetchall()

        document_mapping = {}

        for row in rows:

            document_mapping[row["id"]] = StoredDocument(
                name=row["name"],
                content=row["content"],
                transcript=row["transcript"]
            )

        return [
            document_mapping[document_id]
            for document_id in selected_ids
            if document_id in document_mapping
        ]

    finally:

        connection.close()


# -----------------------------------------
# DELETE DOCUMENT
# -----------------------------------------

def delete_document(document_id):

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            DELETE FROM selected_documents
            WHERE document_id = ?
        """, (document_id,))

        cursor.execute("""
            DELETE FROM documents
            WHERE id = ?
        """, (document_id,))

        connection.commit()

    finally:

        connection.close()


# -----------------------------------------
# INITIALIZE DATABASE WHEN IMPORTED
# -----------------------------------------

initialize_database()
