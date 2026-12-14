
import json
import os
import random
import re
import uuid
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from google import genai
from services.branding import show_header

from evaluation.database import (
    initialize_database,
    add_document,
    add_questions,
    get_documents,
    get_document_questions,
    update_question,
    delete_question,
    set_document_status,
    delete_document,
    get_published_subjects,
    get_subject_questions,
)

from src.smart_tutor.document_reader import extract_documents


# ---------------------------------------------------------
# PAGE SETUP
# ---------------------------------------------------------

st.set_page_config(
    page_title="Evaluation",
    page_icon="📝",
    layout="wide"
)

ROOT = Path(__file__).resolve().parent.parent
CSS_FILE = ROOT / "static" / "style.css"
UPLOAD_DIR = ROOT / "data" / "evaluation_documents"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

load_dotenv(ROOT / ".env")
initialize_database()


if CSS_FILE.exists():
    st.markdown(
        f"<style>{CSS_FILE.read_text(encoding='utf-8')}</style>",
        unsafe_allow_html=True
    )

show_header("Evaluation", "Upload question documents and manage student evaluations.")

st.markdown("""
<style>
[data-testid="stSidebar"] {
    display: none !important;
}

.evaluation-header {
    background: rgba(255,255,255,.78);
    border: 1px solid #dfe4ea;
    border-radius: 14px;
    padding: 18px 22px;
    margin: 8px 0 22px 0;
}

.evaluation-card {
    background: rgba(255,255,255,.88);
    border: 1px solid #dfe4ea;
    border-radius: 12px;
    padding: 18px;
    margin-bottom: 14px;
}

.question-number {
    color: #5b7796;
    font-weight: 600;
    margin: 8px 0;
}

.result-card {
    background: #cfe0f2;
    border: 1px solid #dfe4ea;
    border-radius: 12px;
    padding: 16px 10px;
    text-align: center;
}

.result-score {
    color: #081d34;
    font-size: 1.8rem;
    font-weight: 700;
}

[data-testid="stRadio"] [role="radiogroup"] {
    display: flex;
    flex-direction: column;
    gap: 10px;
    width: 100%;
}

[data-testid="stRadio"] [role="radiogroup"] label {
    width: 100%;
    min-height: 58px;
    padding: 13px 17px;
    box-sizing: border-box;
    background: #fff;
    border: 1px solid #dfe4ea;
    border-radius: 10px;
}

[data-testid="stRadio"] [role="radiogroup"] label:hover {
    border-color: #869e89;
    background: #f7f8f3;
}

.stButton > button {
    background-color: #869e89;
    color: white;
    border: 1px solid #869e89;
    border-radius: 5px;
    font-weight: 600;
}

.stButton > button:hover {
    background-color: #5b7796;
    border-color: #5b7796;
    color: white;
}
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------
# CLEAR TEST STATE
# ---------------------------------------------------------

def clear_test_state():
    for key in list(st.session_state.keys()):
        if key.startswith("eval_answer_widget_"):
            del st.session_state[key]

    keys_to_clear = [
        "eval_started",
        "eval_submitted",
        "eval_questions",
        "eval_answers",
        "eval_current",
        "eval_result",
        "eval_subject",
    ]

    for key in keys_to_clear:
        st.session_state.pop(key, None)


# ---------------------------------------------------------
# TOP NAVIGATION
# ---------------------------------------------------------

empty_col, button_col = st.columns([8, 2], gap="small")

with button_col:
    if st.button(
        "← Back to Home",
        key="back_to_home",
        use_container_width=True
    ):
        st.switch_page("app.py")

# ---------------------------------------------------------
# GEMINI CONFIGURATION
# ---------------------------------------------------------

def get_api_key():
    key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")

    try:
        key = (
            key
            or st.secrets.get("GOOGLE_API_KEY")
            or st.secrets.get("GEMINI_API_KEY")
        )
    except Exception:
        pass

    return key


def get_model_name():
    model = os.getenv("GEMINI_MODEL")

    try:
        model = model or st.secrets.get("GEMINI_MODEL")
    except Exception:
        pass

    return model or "gemini-3.5-flash-lite"


def parse_json_response(response_text):
    text = (response_text or "").strip()

    text = re.sub(
        r"^```(?:json)?\s*",
        "",
        text,
        flags=re.IGNORECASE
    )

    text = re.sub(r"\s*```$", "", text)

    start = text.find("{")
    end = text.rfind("}")

    if start < 0 or end <= start:
        raise ValueError("Gemini did not return a valid JSON object.")

    return json.loads(text[start:end + 1])


def extract_mcqs_from_text(document_text, filename):

    api_key = get_api_key()

    if not api_key:
        raise ValueError(
            "Google API key is missing. Add GOOGLE_API_KEY to your .env file "
            "or Streamlit Secrets."
        )

    source_text = document_text[:45000]

    prompt = f"""
You are extracting multiple-choice questions from a source document.

Extract ONLY MCQs that are actually present in the source.
Do not create, rewrite, complete, or invent questions or options.
Do not guess the correct answer.
If the source does not explicitly identify the correct answer, use null.
If an explanation is not present, use an empty string.
Keep the question and option wording as close to the source as possible.
Each option must be a complete option string.
The answer must exactly match one of the option strings, or be null.
Ignore non-MCQ material.

Return ONLY valid JSON in this exact structure:
{{
  "questions": [
    {{
      "question": "question text",
      "options": ["option 1", "option 2", "option 3", "option 4"],
      "answer": null,
      "explanation": ""
    }}
  ]
}}

Source filename: {filename}

SOURCE DOCUMENT:
{source_text}
"""

    client = genai.Client(api_key=api_key)

    response = client.models.generate_content(
        model=get_model_name(),
        contents=prompt
    )

    data = parse_json_response(response.text)

    cleaned = []

    for item in data.get("questions", []):

        question = str(item.get("question") or "").strip()

        options = item.get("options") or []

        options = [
            str(option).strip()
            for option in options
            if str(option).strip()
        ]

        answer = item.get("answer")

        answer = str(answer).strip() if answer is not None else ""

        explanation = str(item.get("explanation") or "").strip()

        if not question or len(options) < 2:
            continue

        if answer not in options:
            answer = ""

        cleaned.append({
            "question": question,
            "options": options,
            "answer": answer,
            "explanation": explanation
        })

    return cleaned


# ---------------------------------------------------------
# UPLOAD QUESTIONS
# ---------------------------------------------------------

def upload_panel():

    st.subheader("Upload Questions")

    st.write(
        "Enter the subject name yourself. "
        "The subject is not taken from the filename."
    )

    with st.form("evaluation_upload_form", clear_on_submit=False):

        subject = st.text_input(
            "Subject name",
            placeholder="e.g. Computer, Excel Fundamentals, SQL"
        )

        files = st.file_uploader(
            "Choose one or more question documents",
            type=["pdf", "pptx", "docx", "txt", "xlsx"],
            accept_multiple_files=True
        )

        process = st.form_submit_button(
            "Extract and Save Questions",
            type="primary"
        )

    if process:

        subject = subject.strip()

        if not subject:
            st.error("Please enter a subject name.")

        elif not files:
            st.error("Please select at least one document.")

        else:

            progress = st.progress(0)
            success_count = 0
            errors = []

            for index, uploaded_file in enumerate(files):

                try:

                    extracted_text, reader_errors = extract_documents(
                        [uploaded_file]
                    )

                    if reader_errors:
                        errors.extend(reader_errors)

                    if not extracted_text.strip():
                        errors.append(
                            f"{uploaded_file.name}: No readable text found."
                        )
                        progress.progress((index + 1) / len(files))
                        continue

                    questions = extract_mcqs_from_text(
                        extracted_text,
                        uploaded_file.name
                    )

                    if not questions:
                        errors.append(
                            f"{uploaded_file.name}: No MCQs could be extracted."
                        )
                        progress.progress((index + 1) / len(files))
                        continue

                    extension = Path(uploaded_file.name).suffix.lower()

                    stored_name = f"{uuid.uuid4().hex}{extension}"

                    stored_path = UPLOAD_DIR / stored_name

                    stored_path.write_bytes(uploaded_file.getvalue())

                    document_id = add_document(
                        subject,
                        uploaded_file.name,
                        stored_path
                    )

                    add_questions(document_id, questions)

                    success_count += 1

                except Exception as error:
                    errors.append(f"{uploaded_file.name}: {error}")

                progress.progress((index + 1) / len(files))

            if success_count:
                st.success(
                    f"Saved {success_count} document(s) under subject "
                    f"'{subject}'. They are Draft until you publish them."
                )

            for error in errors:
                st.warning(error)

            if success_count:
                st.rerun()


# ---------------------------------------------------------
# MANAGE UPLOADED DOCUMENTS
# ---------------------------------------------------------

def question_management_panel():

    st.subheader("Manage Uploaded Documents")

    documents = get_documents()

    if not documents:
        st.info("No question documents have been uploaded yet.")
        return

    for document in documents:

        label = (
            f"{document['subject']} — {document['filename']} "
            f"({document['status']}, {document['question_count']} questions)"
        )

        with st.expander(label):

            st.caption(
                f"Document ID: {document['id']} | "
                f"Questions without correct answers: "
                f"{document['unanswered_count'] or 0}"
            )

            questions = get_document_questions(document["id"])

            # Only change here: each question has its own dropdown.
            for number, question in enumerate(questions, start=1):

                with st.expander(
                    f"Question {number}: {question['question'][:90]}",
                    expanded=False
                ):

                    with st.form(f"edit_question_{question['id']}"):

                        edited_question = st.text_area(
                            "Question",
                            value=question["question"],
                            key=f"edit_q_text_{question['id']}"
                        )

                        options_text = st.text_area(
                            "Options (one option per line)",
                            value="\n".join(question["options"]),
                            key=f"edit_q_options_{question['id']}",
                            height=120
                        )

                        options = [
                            line.strip()
                            for line in options_text.splitlines()
                            if line.strip()
                        ]

                        existing_answer = question["correct_answer"] or ""

                        answer_choices = [""] + options

                        answer_index = (
                            answer_choices.index(existing_answer)
                            if existing_answer in answer_choices
                            else 0
                        )

                        edited_answer = st.selectbox(
                            "Correct answer (leave blank if not known)",
                            answer_choices,
                            index=answer_index,
                            key=f"edit_q_answer_{question['id']}"
                        )

                        edited_explanation = st.text_area(
                            "Explanation",
                            value=question["explanation"] or "",
                            key=f"edit_q_explanation_{question['id']}"
                        )

                        save_question = st.form_submit_button("Save Question")

                    if save_question:

                        if not edited_question.strip() or len(options) < 2:
                            st.error(
                                "A question and at least two options are required."
                            )

                        elif edited_answer and edited_answer not in options:
                            st.error(
                                "Correct answer must match one of the options."
                            )

                        else:

                            update_question(
                                question["id"],
                                edited_question,
                                options,
                                edited_answer,
                                edited_explanation
                            )

                            st.success("Question updated.")
                            st.rerun()

                    if st.button(
                        "Delete this question",
                        key=f"delete_question_{question['id']}"
                    ):
                        delete_question(question["id"])
                        st.rerun()

            # Original Publish / Unpublish section and behaviour.
            current_status = document["status"]

            if current_status == "Draft":

                if st.button(
                    "Publish this document",
                    key=f"publish_doc_{document['id']}",
                    type="primary"
                ):

                    missing = [
                        q for q in get_document_questions(document["id"])
                        if not q["correct_answer"]
                        or q["correct_answer"] not in q["options"]
                    ]

                    if not questions:
                        st.error("This document has no questions to publish.")

                    elif missing:
                        st.error(
                            f"{len(missing)} question(s) need a valid correct answer. "
                            "Edit those questions before publishing."
                        )

                    else:

                        success, message = set_document_status(
                            document["id"],
                            "Published"
                        )

                        if success:
                            st.success("Document published.")
                            st.rerun()
                        else:
                            st.error(message)

            else:

                if st.button(
                    "Unpublish this document",
                    key=f"unpublish_doc_{document['id']}"
                ):

                    set_document_status(document["id"], "Draft")
                    st.rerun()

            if st.button(
                "Delete this document and its questions",
                key=f"delete_document_{document['id']}"
            ):

                stored_path = delete_document(document["id"])

                if stored_path:
                    try:
                        Path(stored_path).unlink(missing_ok=True)
                    except OSError:
                        pass

                st.success("Document and its questions deleted.")
                st.rerun()


# ---------------------------------------------------------
# STUDENT EVALUATION - TEST SETUP ONLY
# ---------------------------------------------------------

def student_panel():

    st.subheader("Student Evaluation")

    subjects = get_published_subjects()

    if not subjects:
        st.info("No subjects are published yet. Please check again later.")
        return

    subject = st.selectbox(
        "Select Subject",
        subjects,
        key="eval_subject_select"
    )

    available_questions = get_subject_questions(subject)

    available_count = len(available_questions)

    count_options = [
        n for n in (5, 10, 15, 20)
        if n <= available_count
    ]

    if not count_options and available_count:
        count_options = [available_count]

    if available_count:

        question_count = st.selectbox(
            "Number of Questions",
            count_options,
            key="eval_question_count"
        )

        st.caption(
            f"{available_count} published questions available."
        )

        if st.button(
            "Start Test",
            type="primary",
            use_container_width=True
        ):

            chosen = random.sample(
                available_questions,
                min(question_count, available_count)
            )

            clear_test_state()

            st.session_state.eval_questions = chosen
            st.session_state.eval_subject = subject
            st.session_state.eval_answers = {}
            st.session_state.eval_current = 0
            st.session_state.eval_started = True
            st.session_state.eval_submitted = False
            st.session_state.eval_result = None

            st.switch_page("pages/Student_Test.py")

    else:
        st.warning("There are no published questions for this subject.")


# ---------------------------------------------------------
# MAIN TABS
# ---------------------------------------------------------

student_tab, upload_tab = st.tabs([
    "Student Evaluation",
    "Upload Questions"
])

with student_tab:
    student_panel()

with upload_tab:
    upload_panel()
    st.divider()
    question_management_panel()
