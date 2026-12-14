
import hashlib
import json
from pathlib import Path


# Project folder
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Permanent library folder
LIBRARY_DIR = PROJECT_ROOT / "data" / "document_library"

INDEX_FILE = LIBRARY_DIR / "library_index.json"
ACTIVE_FILE = LIBRARY_DIR / "active_documents.json"

LIBRARY_DIR.mkdir(parents=True, exist_ok=True)


class StoredDocument:

    def __init__(self, name, path):
        self.name = name
        self.path = path

    def getvalue(self):
        return self.path.read_bytes()


def read_json(file_path, default):

    if not file_path.exists():
        return default

    try:
        return json.loads(file_path.read_text(encoding="utf-8"))

    except (json.JSONDecodeError, OSError):
        return default


def save_uploaded_files(uploaded_files):

    index = read_json(INDEX_FILE, {})

    for file in uploaded_files:

        file_bytes = file.getvalue()

        file_hash = hashlib.sha256(file_bytes).hexdigest()

        extension = Path(file.name).suffix.lower()

        stored_name = file_hash + extension

        file_path = LIBRARY_DIR / stored_name

        if stored_name not in index:

            file_path.write_bytes(file_bytes)

            index[stored_name] = {
                "name": file.name
            }

    save_json(INDEX_FILE, index)


def save_json(file_path, data):

    file_path.write_text(
        json.dumps(data, indent=4),
        encoding="utf-8"
    )


def get_library_documents():

    index = read_json(INDEX_FILE, {})

    documents = []

    for stored_name, details in index.items():

        file_path = LIBRARY_DIR / stored_name

        if file_path.exists():

            documents.append({
                "id": stored_name,
                "name": details["name"],
                "path": file_path
            })

    return documents


def get_active_documents():

    active_ids = read_json(ACTIVE_FILE, [])

    library = get_library_documents()

    available_ids = {
        document["id"] for document in library
    }

    return [
        document_id
        for document_id in active_ids
        if document_id in available_ids
    ]


def save_active_documents(selected_ids):

    save_json(ACTIVE_FILE, selected_ids)


def load_selected_documents(selected_ids):

    library = get_library_documents()

    selected_documents = []

    for document in library:

        if document["id"] in selected_ids:

            selected_documents.append(
                StoredDocument(
                    document["name"],
                    document["path"]
                )
            )

    return selected_documents


def delete_document(document_id):

    index = read_json(INDEX_FILE, {})

    # Prevent deleting files outside the document library
    if Path(document_id).name != document_id:
        return False

    if document_id not in index:
        return False

    file_path = LIBRARY_DIR / document_id

    # Delete the physical file
    if file_path.exists():
        file_path.unlink()

    # Remove from library index
    del index[document_id]
    save_json(INDEX_FILE, index)

    # Remove from active document selection
    active_ids = read_json(ACTIVE_FILE, [])

    active_ids = [
        item for item in active_ids
        if item != document_id
    ]

    save_json(ACTIVE_FILE, active_ids)

    return True
