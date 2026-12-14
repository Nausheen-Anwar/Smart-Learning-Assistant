
import hashlib
import hmac
import json
import sqlite3
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
DATABASE_PATH = DATA_DIR / "evaluation.db"


def get_connection():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database():
    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS uploader_accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                login_id TEXT NOT NULL COLLATE NOCASE UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS eval_documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject TEXT NOT NULL,
                filename TEXT NOT NULL,
                file_path TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Draft',
                uploaded_at TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS eval_questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id INTEGER NOT NULL,
                question TEXT NOT NULL,
                options TEXT NOT NULL,
                correct_answer TEXT,
                explanation TEXT DEFAULT '',
                FOREIGN KEY (document_id)
                    REFERENCES eval_documents(id) ON DELETE CASCADE
            )
        """)


def _hash_password(password, salt=None):
    salt = salt or hashlib.sha256(os_random_bytes()).hexdigest()
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        200_000
    ).hex()
    return f"{salt}${digest}"


def os_random_bytes():
    import secrets
    return secrets.token_bytes(32)


def register_uploader(login_id, password):
    login_id = login_id.strip()

    if len(login_id) < 4:
        return False, "Login ID must contain at least 4 characters."

    if len(password) < 8:
        return False, "Password must contain at least 8 characters."

    if not login_id or any(ch.isspace() for ch in login_id):
        return False, "Login ID cannot be blank or contain spaces."

    password_hash = _hash_password(password)

    try:
        with get_connection() as connection:
            connection.execute(
                """INSERT INTO uploader_accounts
                   (login_id, password_hash, created_at)
                   VALUES (?, ?, ?)""",
                (
                    login_id,
                    password_hash,
                    datetime.now().isoformat(timespec="seconds")
                )
            )

        return True, "Account created. You can now log in."

    except sqlite3.IntegrityError:
        return False, "This Login ID is already registered."


def authenticate_uploader(login_id, password):
    with get_connection() as connection:
        row = connection.execute(
            "SELECT password_hash FROM uploader_accounts WHERE login_id = ?",
            (login_id.strip(),)
        ).fetchone()

    if not row:
        return False

    try:
        salt, _ = row["password_hash"].split("$", 1)

        return hmac.compare_digest(
            row["password_hash"],
            _hash_password(password, salt)
        )

    except (ValueError, TypeError):
        return False


def has_uploader_accounts():
    with get_connection() as connection:
        return connection.execute(
            "SELECT 1 FROM uploader_accounts LIMIT 1"
        ).fetchone() is not None


def add_document(subject, filename, file_path):
    with get_connection() as connection:
        cursor = connection.execute(
            """INSERT INTO eval_documents
               (subject, filename, file_path, status, uploaded_at)
               VALUES (?, ?, ?, 'Draft', ?)""",
            (
                subject.strip(),
                filename,
                str(file_path),
                datetime.now().strftime("%d-%m-%Y %I:%M %p")
            )
        )
        return cursor.lastrowid


def add_questions(document_id, questions):
    with get_connection() as connection:
        for item in questions:
            options = item.get("options") or []

            connection.execute(
                """INSERT INTO eval_questions
                   (document_id, question, options, correct_answer, explanation)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    document_id,
                    item.get("question", "").strip(),
                    json.dumps(options, ensure_ascii=False),
                    item.get("answer"),
                    item.get("explanation", "")
                )
            )


def get_documents():
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT
                d.*,
                COUNT(q.id) AS question_count,
                SUM(
                    CASE
                        WHEN q.correct_answer IS NULL
                             OR q.correct_answer = ''
                        THEN 1 ELSE 0
                    END
                ) AS unanswered_count
            FROM eval_documents d
            LEFT JOIN eval_questions q ON q.document_id = d.id
            GROUP BY d.id
            ORDER BY d.id DESC
        """).fetchall()

    return [dict(row) for row in rows]


def get_document(document_id):
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM eval_documents WHERE id = ?",
            (document_id,)
        ).fetchone()

    return dict(row) if row else None


def get_document_questions(document_id):
    with get_connection() as connection:
        rows = connection.execute(
            """SELECT * FROM eval_questions
               WHERE document_id = ?
               ORDER BY id""",
            (document_id,)
        ).fetchall()

    result = []

    for row in rows:
        item = dict(row)
        item["options"] = json.loads(item["options"])
        result.append(item)

    return result


def update_question(question_id, question, options, correct_answer, explanation):
    with get_connection() as connection:
        connection.execute(
            """UPDATE eval_questions
               SET question = ?, options = ?, correct_answer = ?, explanation = ?
               WHERE id = ?""",
            (
                question.strip(),
                json.dumps(options, ensure_ascii=False),
                correct_answer or None,
                explanation.strip(),
                question_id
            )
        )


def delete_question(question_id):
    with get_connection() as connection:
        connection.execute(
            "DELETE FROM eval_questions WHERE id = ?",
            (question_id,)
        )


# ORIGINAL PUBLISHING VALIDATION
def set_document_status(document_id, status):
    if status not in ("Draft", "Published"):
        return False, "Invalid document status."

    with get_connection() as connection:

        if status == "Published":

            rows = connection.execute(
                """SELECT question, options, correct_answer
                   FROM eval_questions
                   WHERE document_id = ?""",
                (document_id,)
            ).fetchall()

            if not rows:
                return False, "Add at least one question before publishing."

            for row in rows:
                options = json.loads(row["options"])

                if not row["question"].strip() or not row["correct_answer"]:
                    return False, "Every question needs a correct answer before publishing."

                if row["correct_answer"] not in options:
                    return False, "A correct answer does not match its options. Please review it."

        connection.execute(
            "UPDATE eval_documents SET status = ? WHERE id = ?",
            (status, document_id)
        )

    return True, f"Document {status.lower()}."


def delete_document(document_id):
    with get_connection() as connection:
        row = connection.execute(
            "SELECT file_path FROM eval_documents WHERE id = ?",
            (document_id,)
        ).fetchone()

        if not row:
            return None

        connection.execute(
            "DELETE FROM eval_questions WHERE document_id = ?",
            (document_id,)
        )

        connection.execute(
            "DELETE FROM eval_documents WHERE id = ?",
            (document_id,)
        )

        return row["file_path"]


def get_published_subjects():
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT DISTINCT d.subject
            FROM eval_documents d
            JOIN eval_questions q ON q.document_id = d.id
            WHERE d.status = 'Published'
            ORDER BY d.subject COLLATE NOCASE
        """).fetchall()

    return [row["subject"] for row in rows]


def get_subject_questions(subject):
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT
                q.id,
                q.question,
                q.options,
                q.correct_answer,
                q.explanation
            FROM eval_questions q
            JOIN eval_documents d ON d.id = q.document_id
            WHERE d.subject = ?
              AND d.status = 'Published'
            ORDER BY q.id
        """, (subject,)).fetchall()

    return [
        {
            "id": row["id"],
            "question": row["question"],
            "options": json.loads(row["options"]),
            "answer": row["correct_answer"],
            "explanation": row["explanation"] or "No explanation available."
        }
        for row in rows
    ]
