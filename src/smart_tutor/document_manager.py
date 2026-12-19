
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

    connection = sqlite3.connect(
        DATABASE_FILE,
        timeout=30
    )

    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 30000")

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
                uploaded_at TEXT NOT NULL,
                transcript TEXT,
                session_id TEXT

            )
        """)

        cursor.execute("PRAGMA table_info(documents)")

        document_columns = {
            row["name"] for row in cursor.fetchall()
        }

        if "transcript" not in document_columns:

            cursor.execute("""
                ALTER TABLE documents
                ADD COLUMN transcript TEXT
            """)

        if "session_id" not in document_columns:

            cursor.execute("""
                ALTER TABLE documents
                ADD COLUMN session_id TEXT
            """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS selected_documents (

                document_id TEXT PRIMARY KEY,

                session_id TEXT NOT NULL,

                FOREIGN KEY(document_id)
                    REFERENCES documents(id)
                    ON DELETE CASCADE

            )
        """)

        cursor.execute("PRAGMA table_info(selected_documents)")

        selection_columns = {
            row["name"] for row in cursor.fetchall()
        }

        # Support an existing database where session_id
        # is already a required column.
        if "session_id" not in selection_columns:

            cursor.execute("""
                ALTER TABLE selected_documents
                ADD COLUMN session_id TEXT
            """)

            # Populate session IDs for existing selections.
            cursor.execute("""
                UPDATE selected_documents
                SET session_id = (
                    SELECT session_id
                    FROM documents
                    WHERE documents.id =
                          selected_documents.document_id
                )
            """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_documents_session
            ON documents(session_id)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_selected_session
            ON selected_documents(session_id)
        """)

        connection.commit()

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()


# -----------------------------------------
# STORED DOCUMENT OBJECT
# -----------------------------------------

class StoredDocument:

    def __init__(self, name, content, transcript=None):

        self.name = name
        self._content = content
        self.transcript = transcript
        self._position = 0

    def getvalue(self):

        return self._content

    def read(self, size=-1):

        if size is None or size < 0:

            result = self._content[self._position:]

            self._position = len(self._content)

            return result

        end_position = self._position + size

        result = self._content[
            self._position:end_position
        ]

        self._position = end_position

        return result

    def seek(self, position, whence=0):

        if whence == 0:

            self._position = position

        elif whence == 1:

            self._position += position

        elif whence == 2:

            self._position = len(self._content) + position

        self._position = max(
            0,
            min(self._position, len(self._content))
        )

        return self._position


# -----------------------------------------
# SAVE UPLOADED DOCUMENTS TEMPORARILY
# -----------------------------------------

def save_uploaded_files(uploaded_files, session_id):

    if not session_id:

        raise ValueError("A session ID is required.")

    saved_ids = []

    connection = get_connection()

    try:

        cursor = connection.cursor()

        for uploaded_file in uploaded_files:

            content = uploaded_file.getvalue()

            if not content:
                continue

            file_id = str(uuid.uuid4())

            file_name = uploaded_file.name

            extension = Path(file_name).suffix.lower()

            uploaded_at = datetime.now().isoformat(
                timespec="seconds"
            )

            cursor.execute("""
                INSERT INTO documents (

                    id,
                    name,
                    extension,
                    content,
                    uploaded_at,
                    session_id

                )

                VALUES (?, ?, ?, ?, ?, ?)

            """, (
                file_id,
                file_name,
                extension,
                sqlite3.Binary(content),
                uploaded_at,
                session_id
            ))

            saved_ids.append(file_id)

        connection.commit()

        return saved_ids

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()


# -----------------------------------------
# SAVE VIDEO AND TRANSCRIPT TEMPORARILY
# -----------------------------------------

def save_uploaded_video(
    uploaded_video,
    transcript,
    session_id
):

    if not session_id:

        raise ValueError("A session ID is required.")

    content = uploaded_video.getvalue()

    if not content:

        raise ValueError("The uploaded video is empty.")

    connection = get_connection()

    try:

        file_id = str(uuid.uuid4())

        file_name = uploaded_video.name

        extension = Path(file_name).suffix.lower()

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
                transcript,
                session_id

            )

            VALUES (?, ?, ?, ?, ?, ?, ?)

        """, (
            file_id,
            file_name,
            extension,
            sqlite3.Binary(content),
            uploaded_at,
            transcript,
            session_id
        ))

        connection.commit()

        return file_id

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()


# -----------------------------------------
# GET DOCUMENTS FOR THIS SESSION
# -----------------------------------------

def get_library_documents(session_id):

    if not session_id:
        return []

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

            WHERE session_id = ?

            ORDER BY uploaded_at DESC

        """, (session_id,))

        return [
            dict(row)
            for row in cursor.fetchall()
        ]

    finally:

        connection.close()


# -----------------------------------------
# GET SELECTED DOCUMENT IDS
# -----------------------------------------

def get_active_documents(session_id):

    if not session_id:
        return []

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            SELECT document_id

            FROM selected_documents

            WHERE session_id = ?

        """, (session_id,))

        return [
            row["document_id"]
            for row in cursor.fetchall()
        ]

    finally:

        connection.close()


# -----------------------------------------
# SAVE SELECTED DOCUMENTS
# -----------------------------------------

def save_active_documents(selected_ids, session_id):

    if not session_id:

        raise ValueError("A session ID is required.")

    selected_ids = list(
        dict.fromkeys(selected_ids or [])
    )

    connection = get_connection()

    try:

        cursor = connection.cursor()

        # Check that every selected document belongs
        # to the current session.

        valid_ids = set()

        if selected_ids:

            placeholders = ",".join(
                "?" for _ in selected_ids
            )

            cursor.execute(f"""
                SELECT id

                FROM documents

                WHERE session_id = ?

                AND id IN ({placeholders})

            """, [session_id, *selected_ids])

            valid_ids = {
                row["id"]
                for row in cursor.fetchall()
            }

        if valid_ids != set(selected_ids):

            raise ValueError(
                "One or more selected documents do not "
                "belong to the current session."
            )

        # Delete only this session's previous selection.

        cursor.execute("""
            DELETE FROM selected_documents

            WHERE session_id = ?

        """, (session_id,))

        # Save the new selection.
        # Both columns are supplied explicitly.

        for document_id in selected_ids:

            cursor.execute("""
                INSERT INTO selected_documents (

                    document_id,
                    session_id

                )

                VALUES (?, ?)

            """, (
                document_id,
                session_id
            ))

        connection.commit()

        # Verify the saved selection.

        cursor.execute("""
            SELECT document_id

            FROM selected_documents

            WHERE session_id = ?

        """, (session_id,))

        saved_ids = {
            row["document_id"]
            for row in cursor.fetchall()
        }

        if saved_ids != set(selected_ids):

            raise RuntimeError(
                "The selected documents could not be "
                "verified after saving."
            )

        return list(saved_ids)

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()


# -----------------------------------------
# LOAD SELECTED DOCUMENTS
# -----------------------------------------

def load_selected_documents(selected_ids, session_id):

    if not selected_ids or not session_id:
        return []

    selected_ids = list(
        dict.fromkeys(selected_ids)
    )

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

            AND session_id = ?

        """, [*selected_ids, session_id])

        document_mapping = {}

        for row in cursor.fetchall():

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
# DELETE ONE DOCUMENT
# -----------------------------------------

def delete_document(document_id, session_id):

    if not document_id or not session_id:
        return

    connection = get_connection()

    try:

        connection.execute("""
            DELETE FROM documents

            WHERE id = ?

            AND session_id = ?

        """, (
            document_id,
            session_id
        ))

        connection.commit()

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()


# -----------------------------------------
# CLEAR TEMPORARY SESSION DOCUMENTS
# -----------------------------------------

def clear_session_documents(session_id):

    if not session_id:
        return

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            DELETE FROM selected_documents

            WHERE session_id = ?

        """, (session_id,))

        cursor.execute("""
            DELETE FROM documents

            WHERE session_id = ?

        """, (session_id,))

        connection.commit()

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()

print("DOCUMENT MANAGER LOADED")
print("CLEAR SESSION FUNCTION:", "clear_session_documents" in globals())

# -----------------------------------------
# INITIALIZE DATABASE
# -----------------------------------------

initialize_database()
