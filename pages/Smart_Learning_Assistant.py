import sys
import uuid

from pathlib import Path
from html import escape
from urllib.parse import quote_plus

from services.branding import show_header

import streamlit as st
import streamlit.components.v1 as components


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "src"))


from smart_tutor.document_reader import (
    extract_documents,
    get_preview_sections,
)

from smart_tutor.document_manager import (
    save_uploaded_files,
    get_library_documents,
    get_active_documents,
    save_active_documents,
    load_selected_documents,
    clear_session_documents,
    save_uploaded_video,
)

from smart_tutor.crew import SmartTutor


# -----------------------------------------
# CACHED TUTOR CREW
# -----------------------------------------

@st.cache_resource
def get_cached_tutor_crew():

    tutor = SmartTutor()

    return tutor.crew()


from services.export_service import (
    create_docx,
    create_pdf,
)

from services.speech_service import create_speech

from smart_tutor.video_processor import (
    generate_video_transcript,
)


# -----------------------------------------
# PAGE CONFIGURATION
# -----------------------------------------

st.set_page_config(
    page_title="Smart AI Tutor",
    page_icon="🤖",
    layout="wide",
)


# -----------------------------------------
# LOAD EXISTING CSS
# -----------------------------------------

css_file = ROOT / "static" / "style.css"

if css_file.exists():

    st.markdown(
        f"<style>{css_file.read_text(encoding='utf-8')}</style>",
        unsafe_allow_html=True,
    )


show_header(
    "Smart AI Tutor",
    "Your personal learning assistant"
)


# -----------------------------------------
# PAGE HEADING
# -----------------------------------------

empty_col, top_right = st.columns([5, 1])

with top_right:

    back_to_home = st.button(
        "← Back to Home",
        use_container_width=True,
    )


# -----------------------------------------
# SESSION STATE
# -----------------------------------------

defaults = {
    "messages": [],
    "document_context": "",
    "active_signature": "",
    "document_errors": [],
    "active_selection_initialized": False,
    "preview_document_id": None,
    "last_question": "",
    "latest_tutor_audio": None,
    "selection_save_message": "",
    "_preview_sections_cache": {},
}

for key, default in defaults.items():

    if key not in st.session_state:

        st.session_state[key] = default


if "temporary_session_id" not in st.session_state:

    st.session_state.temporary_session_id = str(uuid.uuid4())


if "document_upload_widget_version" not in st.session_state:

    st.session_state.document_upload_widget_version = 0


if "video_upload_widget_version" not in st.session_state:

    st.session_state.video_upload_widget_version = 0


session_id = st.session_state.temporary_session_id


# -----------------------------------------
# PREVIEW CACHE
# -----------------------------------------

def get_cached_preview_sections(document_id, preview_file):

    cache = st.session_state.setdefault(
        "_preview_sections_cache",
        {}
    )

    cache_key = str(document_id)

    if cache_key not in cache:

        sections = get_preview_sections(preview_file)

        cache[cache_key] = sections

        while len(cache) > 3:

            oldest_key = next(iter(cache))

            del cache[oldest_key]

    return cache[cache_key]


# -----------------------------------------
# BACK TO HOME RESET
# -----------------------------------------

if back_to_home:

    clear_session_documents(session_id)

    reset_keys = [
        "messages",
        "document_context",
        "active_signature",
        "document_errors",
        "active_selection_initialized",
        "preview_document_id",
        "last_question",
        "latest_tutor_audio",
        "answer_language",
        "virtual_hindi_keyboard_choice",
        "external_workspace_query",
        "external_workspace_engine",
        "ws_preview",
        "ws_tutor",
        "ws_external",
        "_preview_sections_cache",
    ]

    for key in reset_keys:

        st.session_state.pop(key, None)

    for key in list(st.session_state.keys()):

        if (
            key.startswith("active_")
            or key.startswith("preview_section_")
        ):

            st.session_state.pop(key, None)

    st.session_state.temporary_session_id = str(uuid.uuid4())

    st.switch_page("app.py")


# -----------------------------------------
# WORKSPACE RADIO BUTTONS
# -----------------------------------------

WORKSPACE_KEYS = [
    "ws_preview",
    "ws_tutor",
    "ws_external",
]


def choose_workspace(clicked_key):

    for key in WORKSPACE_KEYS:

        if key != clicked_key:

            st.session_state[key] = None


def workspace_button(name, key, description):

    return st.radio(
        name,
        [name],
        index=None,
        key=key,
        format_func=lambda option: f"**{option}**",
        captions=[description],
        label_visibility="collapsed",
        on_change=choose_workspace,
        args=(key,),
    )


# -----------------------------------------
# SIDEBAR
# -----------------------------------------

with st.sidebar:

    st.header("📚 Learning Documents")

    uploaded_files = st.file_uploader(
        "Upload Learning documents",
        type=[
            "pdf",
            "pptx",
            "docx",
            "txt",
            "xlsx",
        ],
        accept_multiple_files=True,
        key=(
            f"training_uploads_"
            f"{st.session_state.document_upload_widget_version}"
        ),
    )

    if uploaded_files:

        try:

            new_document_ids = save_uploaded_files(
                uploaded_files,
                session_id,
            )

            st.session_state.document_upload_widget_version += 1

            st.session_state.active_selection_initialized = False

            st.session_state.active_signature = "__reload__"

            st.success(
                f"{len(new_document_ids)} document(s) uploaded successfully."
            )

            st.rerun()

        except Exception as error:

            st.error(
                f"Could not upload documents: {error}"
            )

    st.divider()

    st.subheader("🎥 Upload Learning Video")

    uploaded_video = st.file_uploader(
        "Upload MP4 or MOV video",
        type=["mp4", "mov"],
        accept_multiple_files=False,
        key=(
            f"learning_video_upload_"
            f"{st.session_state.video_upload_widget_version}"
        ),
        help=(
            "Maximum video size: 100 MB. "
            "Maximum duration: 30 minutes."
        ),
    )

    if st.button(
        "Generate Transcript and Upload Video",
        use_container_width=True,
        key="save_learning_video",
    ):

        if uploaded_video is None:

            st.warning("Please upload a video first.")

        elif uploaded_video.size > 100 * 1024 * 1024:

            st.error("Video size must not exceed 100 MB.")

        else:

            try:

                with st.spinner(
                    "Checking video and generating transcript using Gemini..."
                ):

                    transcript = generate_video_transcript(
                        uploaded_video
                    )

                    video_document_id = save_uploaded_video(
                        uploaded_video,
                        transcript,
                        session_id,
                    )

                st.session_state.video_upload_widget_version += 1

                st.session_state.active_selection_initialized = False

                st.session_state.active_signature = "__reload__"

                st.success(
                    "Video and transcript uploaded successfully!"
                )

                st.rerun()

            except Exception as error:

                st.error(
                    f"Could not process video: {error}"
                )

    st.divider()

    library = get_library_documents(session_id)

    st.subheader("🎯 Selected Documents")

    if st.session_state.selection_save_message:

        st.success(st.session_state.selection_save_message)

        st.session_state.selection_save_message = ""

    st.caption(
        "Tick the documents you want the tutor to use."
    )

    current_active = get_active_documents(session_id)

    if not st.session_state.active_selection_initialized:

        for document in library:

            st.session_state[
                f"active_{document['id']}"
            ] = document["id"] in current_active

        st.session_state.active_selection_initialized = True

    selected_now = []

    if library:

        for document in library:

            checkbox_key = f"active_{document['id']}"

            if checkbox_key not in st.session_state:

                st.session_state[checkbox_key] = (
                    document["id"] in current_active
                )

            if st.checkbox(
                document["name"],
                key=checkbox_key,
            ):

                selected_now.append(document["id"])

        st.caption(
            f"{len(selected_now)} document(s) selected"
        )

        if st.button(
            "Save Selected Document Selection",
            use_container_width=True,
        ):

            try:

                saved_ids = save_active_documents(
                    selected_now,
                    session_id,
                )

                st.session_state.active_signature = "__reload__"

                st.session_state.selection_save_message = (
                    f"{len(saved_ids)} document(s) saved successfully."
                )

                st.rerun()

            except Exception as error:

                st.error(
                    f"Could not save selected documents: {error}"
                )

    else:

        st.info("Upload documents to see them here.")

    selected_ids = get_active_documents(session_id)

    # -------------------------------------
    # WORKSPACE VIEW SELECTOR
    # -------------------------------------

    st.divider()

    st.subheader("📖 Choose Your Workspace")

    st.markdown(
        """
        <style>
        [class*="st-key-ws_"] label [data-testid="stMarkdownContainer"] p {
            font-size: 1.1rem !important;
            font-weight: 700 !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    preview_choice = workspace_button(
        "Document Preview",
        "ws_preview",
        "Read selected document and review your selected documents. Browse pages, "
        "slides or worksheets, select text and listen to the content ",
    )

    if preview_choice:

        active_library_docs = [
            document
            for document in library
            if document["id"] in selected_ids
        ]

        if active_library_docs:

            preview_options = {
                document["name"]: document["id"]
                for document in active_library_docs
            }

            preview_names = list(preview_options.keys())

            preview_ids = list(preview_options.values())

            current_id = st.session_state.preview_document_id

            current_index = (
                preview_ids.index(current_id)
                if current_id in preview_ids
                else 0
            )

            chosen_preview_name = st.selectbox(
                "Choose a document to preview",
                preview_names,
                index=current_index,
                key="preview_document_selector",
            )

            st.session_state.preview_document_id = (
                preview_options[chosen_preview_name]
            )

        else:

            st.info("Select a document to preview it.")

    tutor_choice = workspace_button(
        "Ask Question From Above Selected Documents",
        "ws_tutor",
        "Consult tutor for questions and answers about"
        "your selected Learning documents.",
    )

    external_choice = workspace_button(
        "External Resources",
        "ws_external",
        "Search the internet using Google, Brave, YouTube, Reddit "
        "or Yahoo to find additional learning materials and "
        "information beyond your uploaded documents.",
    )

    workspace_view = (
        preview_choice
        or tutor_choice
        or external_choice
    )

    st.divider()

    language = st.selectbox(
        "Answer language",
        ["English", "Hindi"],
        key="answer_language",
    )

    if language == "Hindi":

        st.subheader("⌨️ Virtual Hindi Keyboard")

        keyboard_choice = st.radio(
            "Would you like to activate the Virtual Hindi Keyboard?",
            ["No", "Yes"],
            key="virtual_hindi_keyboard_choice",
            horizontal=True,
        )

        if keyboard_choice == "Yes":

            st.link_button(
                "Open Virtual Hindi Keyboard",
                "https://vkboard.com/virtual-hindi-keyboard/#google_vignette",
                use_container_width=True,
            )

            st.caption(
                "The keyboard opens on the VKBoard website. "
                "Type there, copy your Hindi text, and paste it "
                "into the question box."
            )

    st.divider()

    if st.button("Clear Chat", use_container_width=True):

        st.session_state.messages = []

        st.session_state.last_question = ""

        st.session_state.latest_tutor_audio = None

        st.rerun()


# -----------------------------------------
# LOAD SELECTED DOCUMENTS
# -----------------------------------------

current_signature = "|".join(sorted(selected_ids))

if current_signature != st.session_state.active_signature:

    st.session_state.messages = []

    st.session_state.document_context = ""

    st.session_state.active_signature = current_signature

    st.session_state.document_errors = []

    st.session_state.last_question = ""

    st.session_state.latest_tutor_audio = None

    if selected_ids:

        with st.spinner("Reading selected documents..."):

            try:

                active_files = load_selected_documents(
                    selected_ids,
                    session_id,
                )

                document_text, errors = extract_documents(
                    active_files
                )

                st.session_state.document_context = document_text

                st.session_state.document_errors = errors

            except Exception as error:

                st.error(
                    f"Document processing failed: {error}"
                )


# -----------------------------------------
# DOCUMENT PROCESSING WARNINGS
# -----------------------------------------

for error in st.session_state.document_errors:

    st.warning(error)


# -----------------------------------------
# NOTHING SELECTED YET
# -----------------------------------------

if workspace_view is None:

    st.info(
        "👈 Choose a workspace from the sidebar to get started."
    )

    st.stop()


# -----------------------------------------
# EXTERNAL RESOURCES WORKSPACE
# -----------------------------------------

if workspace_view == "External Resources":

    st.header("🌐 External Resources")

    st.caption(
        "Search the web using your preferred search engine."
    )

    search_query = st.text_input(
        "What would you like to search?",
        key="external_workspace_query",
        placeholder="Enter your question or search topic...",
    )

    search_engine = st.selectbox(
        "Choose a search engine",
        [
            "Google",
            "Brave Search",
            "YouTube",
            "Reddit",
            "Yahoo",
        ],
        key="external_workspace_engine",
    )

    search_urls = {
        "Google": "https://www.google.com/search?q=",
        "Bing": "https://www.bing.com/search?q=",
        "Brave Search": "https://search.brave.com/search?q=",
        "YouTube": "https://www.youtube.com/results?search_query=",
        "Reddit": "https://www.reddit.com/search/?q=",
        "Yahoo": "https://search.yahoo.com/search?p=",
    }

    if search_query.strip():

        search_url = (
            search_urls[search_engine]
            + quote_plus(search_query.strip())
        )

        st.link_button(
            "🔍 Search Now",
            search_url,
            use_container_width=True,
        )

    else:

        st.info(
            "Enter a search question to get started."
        )

    st.stop()


# -----------------------------------------
# DOCUMENT PREVIEW
# -----------------------------------------

if workspace_view == "Document Preview":

    preview_document_id = st.session_state.preview_document_id

    if selected_ids and preview_document_id:

        preview_cache = st.session_state.setdefault(
            "_preview_sections_cache",
            {}
        )

        cache_key = str(preview_document_id)

        preview_sections = preview_cache.get(cache_key)

        preview_name = next(
            (
                document["name"]
                for document in library
                if document["id"] == preview_document_id
            ),
            "Selected document",
        )

        if preview_sections is None:

            preview_files = load_selected_documents(
                [preview_document_id],
                session_id,
            )

            if preview_files:

                preview_file = preview_files[0]

                preview_name = preview_file.name

                try:

                    with st.spinner(
                        "Preparing document preview..."
                    ):

                        preview_sections = get_cached_preview_sections(
                            preview_document_id,
                            preview_file,
                        )

                except Exception as error:

                    st.warning(
                        f"Could not preview this document: {error}"
                    )

                    preview_sections = None

            else:

                st.warning(
                    "The selected preview document could not be loaded."
                )

        if preview_sections is not None:

            st.subheader(f"👁️ Preview: {preview_name}")

            if preview_sections:

                section_titles = [
                    title
                    for title, content in preview_sections
                ]

                selected_section_index = st.selectbox(
                    "Choose a page, slide, paragraph, line, worksheet or video transcript",
                    range(len(section_titles)),
                    format_func=lambda index: section_titles[index],
                    key=f"preview_section_{preview_document_id}",
                )

                section_title, section_text = preview_sections[
                    selected_section_index
                ]

                if section_text.strip():

                    safe_title = escape(section_title)

                    safe_text = escape(section_text)

                    hindi_characters = sum(
                        1 for char in section_text
                        if "\u0900" <= char <= "\u097F"
                    )

                    speech_language = (
                        "hi-IN"
                        if hindi_characters > 0
                        else "en-US"
                    )

                    preview_html = f"""
                    <div style="
                        font-family: Arial, sans-serif;
                        background: white;
                        border: 1px solid #dfe4ea;
                        border-radius: 8px;
                        padding: 16px;
                        color: #263445;
                    ">

                        <div style="
                            font-weight:700;
                            margin-bottom:12px;
                        ">
                            {safe_title}
                        </div>

                        <div
                            id="previewText"
                            style="
                                max-height:360px;
                                overflow:auto;
                                line-height:1.7;
                                white-space:pre-wrap;
                                user-select:text;
                                padding:10px;
                                border:1px solid #eeeeee;
                            "
                        >{safe_text}</div>

                        <div style="
                            display:flex;
                            flex-wrap:wrap;
                            gap:8px;
                            margin-top:14px;
                        ">

                            <button onclick="readSelectedText()">
                                🔊 Read Selected Text
                            </button>

                            <button onclick="readCompleteSection()">
                                ▶ Read Complete Section
                            </button>

                            <button onclick="window.speechSynthesis.pause()">
                                ⏸ Pause
                            </button>

                            <button onclick="window.speechSynthesis.resume()">
                                ▶ Resume
                            </button>

                            <button onclick="stopPreviewSpeech()">
                                ■ Stop
                            </button>

                            <label>
                                Speed:

                                <select id="speechRate">
                                    <option value="0.4">0.4x - Very slow</option>
                                    <option value="0.5">0.5x - Slow</option>
                                    <option value="0.6">0.6x</option>
                                    <option value="0.75">0.75x</option>
                                    <option value="1" selected>1x - Normal</option>
                                    <option value="1.25">1.25x</option>
                                    <option value="1.5">1.5x</option>
                                </select>
                            </label>

                        </div>

                        <div
                            id="speechStatus"
                            style="
                                margin-top:10px;
                                font-size:12px;
                                color:#5b7796;
                            "
                        >
                            Select text with your mouse and click
                            Read Selected Text.
                        </div>

                    </div>

                    <script>

                    const speechLanguage = "{speech_language}";

                    let currentUtterance = null;


                    // -------------------------------------
                    // CLEAN TEXT FOR PREVIEW SPEECH ONLY
                    // -------------------------------------

                    function cleanTextForSpeech(text) {{

                        return text

                            // Remove timestamps from speech,
                            // but keep them visible in the preview.
                            .replace(
                                /^\\s*\\[?\\d{{1,2}}:\\d{{2}}(?::\\d{{2}})?\\]?\\s*/gm,
                                ""
                            )

                            .replace(/^\\s{{0,3}}#{{1,6}}\\s*/gm, "")

                            .replace(/\\[([^\\]]+)\\]\\([^)]+\\)/g, "$1")

                            .replace(/`([^`]+)`/g, "$1")

                            .replace(/\\*\\*|__|~~/g, "")

                            .replace(/^\\s*(?:-{{3,}}|_{{3,}}|\\*{{3,}})\\s*$/gm, " ")

                            .replace(/(?<!\\w)-{{2,}}(?!\\w)/g, " ")

                            .replace(/[–—―]+/g, " ")

                            .replace(/^\\s*[-*+]\\s+/gm, "")

                            .replace(/[ \\t]+/g, " ")

                            .replace(/\\n{{3,}}/g, "\\n\\n")

                            .trim();
                    }}


                    // -------------------------------------
                    // STOP SPEECH
                    // -------------------------------------

                    function stopPreviewSpeech() {{

                        window.speechSynthesis.cancel();

                        currentUtterance = null;

                        const status = document.getElementById(
                            "speechStatus"
                        );

                        if (status) {{

                            status.innerText = "Speech stopped.";

                        }}
                    }}


                    // -------------------------------------
                    // SPEAK TEXT
                    // -------------------------------------

                    function speakText(text) {{

                        const cleanedText = cleanTextForSpeech(text);

                        if (!cleanedText) {{

                            document.getElementById(
                                "speechStatus"
                            ).innerText =
                                "Please select some readable text first.";

                            return;
                        }}

                        stopPreviewSpeech();

                        const utterance =
                            new SpeechSynthesisUtterance(cleanedText);

                        currentUtterance = utterance;

                        utterance.lang = speechLanguage;

                        const speedSelector = document.getElementById(
                            "speechRate"
                        );

                        const selectedRate = speedSelector
                            ? parseFloat(speedSelector.value)
                            : 0.5;

                        utterance.rate = selectedRate;

                        utterance.onstart = function() {{

                            if (currentUtterance !== utterance) {{
                                return;
                            }}

                            document.getElementById(
                                "speechStatus"
                            ).innerText =
                                "Reading aloud at " + selectedRate + "x speed...";

                        }};

                        utterance.onend = function() {{

                            if (currentUtterance !== utterance) {{
                                return;
                            }}

                            currentUtterance = null;

                            document.getElementById(
                                "speechStatus"
                            ).innerText = "Finished reading.";

                        }};

                        utterance.onerror = function() {{

                            if (currentUtterance !== utterance) {{
                                return;
                            }}

                            currentUtterance = null;

                            document.getElementById(
                                "speechStatus"
                            ).innerText =
                                "Speech could not be played.";

                        }};

                        window.speechSynthesis.speak(utterance);
                    }}


                    // -------------------------------------
                    // READ SELECTED TEXT
                    // -------------------------------------

                    function readSelectedText() {{

                        const selectedText =
                            window.getSelection().toString();

                        speakText(selectedText);
                    }}


                    // -------------------------------------
                    // READ COMPLETE SECTION
                    // -------------------------------------

                    function readCompleteSection() {{

                        const completeText =
                            document.getElementById(
                                "previewText"
                            ).innerText;

                        speakText(completeText);
                    }}


                    window.addEventListener(
                        "pagehide",
                        stopPreviewSpeech
                    );

                    window.addEventListener(
                        "beforeunload",
                        stopPreviewSpeech
                    );

                    </script>
                    """

                    components.html(
                        preview_html,
                        height=530,
                        scrolling=True,
                    )

                else:

                    st.info(
                        "No extractable text is available in this section."
                    )

            else:

                st.info(
                    "No readable text was found in this document."
                )

            if preview_name.lower().endswith(".pdf"):

                st.caption(
                    "Do not contain selectable text."
                )

    else:

        st.info(
            "Please select at least one document "
            "to preview it."
        )

    st.stop()


# -----------------------------------------
# TUTOR CHAT
# -----------------------------------------

st.header("💬 Ask Your Tutor")


if not selected_ids:

    st.info(
        "Select at least one document using the checkboxes "
        "in the sidebar, then click Save Selected Document Selection."
    )

elif not st.session_state.document_context.strip():

    st.warning(
        "No readable text was found in the selected documents."
    )

else:

    st.success(
        f"Your tutor is ready! Using {len(selected_ids)} selected document(s)."
    )

    for message in st.session_state.messages:

        with st.chat_message(message["role"]):

            st.markdown(message["content"])

    question = st.chat_input(
        "Ask something about your learning material..."
    )

    if question:

        st.session_state.latest_tutor_audio = None

        st.session_state.last_question = question

        st.session_state.messages.append(
            {
                "role": "user",
                "content": question,
            }
        )

        with st.chat_message("user"):

            st.markdown(question)

        with st.chat_message("assistant"):

            with st.spinner(
                "Your tutor is preparing a practical, step-by-step answer..."
            ):

                try:

                    tutor_crew = get_cached_tutor_crew()

                    result = tutor_crew.kickoff(
                        inputs={
                            "document_context": (
                                st.session_state.document_context
                            ),
                            "question": question,
                            "language": language,
                        }
                    )

                    answer = result.raw

                    st.markdown(answer)

                    st.session_state.messages.append(
                        {
                            "role": "assistant",
                            "content": answer,
                        }
                    )

                except Exception as error:

                    st.error(
                        f"Something went wrong: {error}"
                    )


# -----------------------------------------
# DOWNLOAD AND TEXT-TO-SPEECH
# -----------------------------------------

assistant_messages = [
    item["content"]
    for item in st.session_state.messages
    if item["role"] == "assistant"
]


if assistant_messages:

    latest_answer = assistant_messages[-1]

    st.divider()

    st.subheader("Save or listen to this answer")

    download_col1, download_col2, download_col3, listen_col = (
        st.columns(4)
    )

    with download_col1:

        st.download_button(
            "Download TXT",
            data=latest_answer,
            file_name="tutor_answer.txt",
            mime="text/plain",
            use_container_width=True,
        )

    with download_col2:

        try:

            docx_bytes = create_docx(latest_answer)

            st.download_button(
                "Download Word",
                data=docx_bytes,
                file_name="tutor_answer.docx",
                mime=(
                    "application/vnd.openxmlformats-officedocument."
                    "wordprocessingml.document"
                ),
                use_container_width=True,
            )

        except Exception as error:

            st.error(f"Word export error: {error}")

    with download_col3:

        try:

            pdf_bytes = create_pdf(latest_answer)

            st.download_button(
                "Download PDF",
                data=pdf_bytes,
                file_name="tutor_answer.pdf",
                mime="application/pdf",
                use_container_width=True,
            )

        except Exception as error:

            st.error(f"PDF export error: {error}")

    with listen_col:

        if st.button(
            "🔊 Listen",
            use_container_width=True,
        ):

            try:

                audio_bytes = create_speech(
                    latest_answer,
                    language,
                )

                st.session_state["latest_tutor_audio"] = audio_bytes

            except Exception as error:

                st.error(
                    f"Could not generate audio: {error}"
                )

    if st.session_state.get("latest_tutor_audio"):

        st.audio(
            st.session_state["latest_tutor_audio"],
            format="audio/mp3",
        )
