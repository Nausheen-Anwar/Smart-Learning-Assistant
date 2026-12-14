from services.branding import show_header
import streamlit as st

from pathlib import Path


# ---------------------------------------------------------
# PAGE SETUP
# ---------------------------------------------------------

st.set_page_config(
    page_title="Student Test",
    page_icon="📝",
    layout="wide"
)

ROOT = Path(__file__).resolve().parent.parent

CSS_FILE = ROOT / "static" / "style.css"

if CSS_FILE.exists():
    st.markdown(
        f"<style>{CSS_FILE.read_text(encoding='utf-8')}</style>",
        unsafe_allow_html=True
    )

show_header("Smart Learning Assistant")

st.markdown("""
<style>
[data-testid="stSidebar"] {
    display: none !important;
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
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------
# TEST SESSION FUNCTIONS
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


def sync_current_answer():

    questions = st.session_state.get("eval_questions", [])

    current = st.session_state.get("eval_current", 0)

    if current >= len(questions):
        return

    question = questions[current]

    key = f"eval_answer_widget_{question['id']}"

    selected = st.session_state.get(key)

    if selected is not None:
        st.session_state.eval_answers[question["id"]] = selected
    else:
        st.session_state.eval_answers.pop(question["id"], None)


def submit_test():

    sync_current_answer()

    questions = st.session_state.eval_questions
    answers = st.session_state.eval_answers

    review = []
    correct_count = 0

    for question in questions:

        selected = answers.get(question["id"])

        correct = selected == question["answer"]

        if correct:
            correct_count += 1

        review.append({
            "question": question["question"],
            "selected": selected,
            "correct": question["answer"],
            "explanation": (
                question.get("explanation")
                or "No explanation available."
            ),
            "is_correct": correct
        })

    total = len(questions)

    st.session_state.eval_result = {
        "total": total,
        "correct": correct_count,
        "incorrect": total - correct_count,
        "unanswered": total - len(answers),
        "percentage": (
            round(correct_count / total * 100, 2)
            if total else 0
        ),
        "review": review
    }

    st.session_state.eval_submitted = True


# ---------------------------------------------------------
# TOP NAVIGATION
# ---------------------------------------------------------

title_col, button_col = st.columns([8, 2])

with title_col:
    st.title("Student Test")

with button_col:
    if st.button(
        "← Go to Evaluation Page",
        key="go_to_evaluation_page",
        use_container_width=True
    ):
        clear_test_state()
        st.switch_page("pages/Evaluation.py")

# ---------------------------------------------------------
# CHECK TEST SESSION
# ---------------------------------------------------------

if not st.session_state.get("eval_started", False):

    st.warning("No active test was found.")

    if st.button("Go to Evaluation Page"):
        st.switch_page("pages/Evaluation.py")

    st.stop()


# ---------------------------------------------------------
# TEST QUESTIONS
# ---------------------------------------------------------

if not st.session_state.get("eval_submitted", False):

    questions = st.session_state.eval_questions

    current = st.session_state.eval_current

    total = len(questions)

    question = questions[current]

    st.write(f"**Subject:** {st.session_state.eval_subject}")

    st.markdown(
        f'<div class="question-number">'
        f'Question {current + 1} of {total}'
        f'</div>',
        unsafe_allow_html=True
    )

    st.progress((current + 1) / total)

    # Original question navigation.
    nav_columns = st.columns(min(total, 10))

    for index, item in enumerate(questions):

        with nav_columns[index % len(nav_columns)]:

            answered = (
                item["id"] in st.session_state.eval_answers
            )

            marker = "✓ " if answered else ""

            if st.button(
                f"{marker}{index + 1}",
                key=f"eval_nav_{index}",
                use_container_width=True
            ):

                sync_current_answer()

                st.session_state.eval_current = index

                st.rerun()

    st.markdown(
        f"### Q{current + 1}. {question['question']}"
    )

    radio_key = f"eval_answer_widget_{question['id']}"

    if radio_key not in st.session_state:

        st.session_state[radio_key] = (
            st.session_state.eval_answers.get(question["id"])
        )

    st.radio(
        "Choose your answer:",
        options=question["options"],
        index=(
            question["options"].index(
                st.session_state[radio_key]
            )
            if st.session_state[radio_key]
            in question["options"]
            else None
        ),
        key=radio_key
    )

    previous_col, next_col, submit_col = st.columns(3)

    with previous_col:

        if current > 0:

            if st.button(
                "← Previous",
                use_container_width=True
            ):

                sync_current_answer()

                st.session_state.eval_current -= 1

                st.rerun()

    with next_col:

        if current < total - 1:

            if st.button(
                "Next →",
                use_container_width=True
            ):

                sync_current_answer()

                st.session_state.eval_current += 1

                st.rerun()

    with submit_col:

        if st.button(
            "Submit Test",
            type="primary",
            use_container_width=True
        ):

            submit_test()

            st.rerun()


# ---------------------------------------------------------
# ORIGINAL RESULT AND ANSWER REVIEW
# ---------------------------------------------------------

else:

    result = st.session_state.eval_result

    st.subheader("Your Test Result")

    st.write(f"**Subject:** {st.session_state.eval_subject}")

    columns = st.columns(4)

    stats = [
        ("Total Questions", result["total"]),
        ("Correct Answers", result["correct"]),
        ("Incorrect Answers", result["incorrect"]),
        ("Your Score", f"{result['percentage']}%")
    ]

    for column, (label, value) in zip(columns, stats):

        with column:

            st.markdown(
                f'<div class="result-card">'
                f'<div class="result-score">{value}</div>'
                f'<p>{label}</p>'
                f'</div>',
                unsafe_allow_html=True
            )

    st.caption(
        f"Unanswered questions: {result['unanswered']}"
    )

    if result["percentage"] >= 80:

        st.success(
            "Excellent work! You have a strong understanding of this subject."
        )

    elif result["percentage"] >= 50:

        st.info(
            "Good effort! Review the explanations to improve your understanding."
        )

    else:

        st.warning(
            "Keep practising! Review the correct answers and explanations below."
        )

    st.divider()

    st.subheader("Review Your Answers")

    # Original review layout: all answers shown as before.
    for number, item in enumerate(result["review"], start=1):

        with st.container(border=True):

            st.markdown(
                f"**Q{number}. {item['question']}**"
            )

            if item["is_correct"]:
                st.success("Correct answer")
            else:
                st.error("Incorrect answer")

            st.write(
                f"**Your answer:** "
                f"{item['selected'] or 'Not attempted'}"
            )

            st.write(
                f"**Correct answer:** "
                f"{item['correct'] or 'Not provided'}"
            )

            st.info(
                f"Explanation: {item['explanation']}"
            )

    if st.button(
        "Try Another Test",
        type="primary",
        use_container_width=True
    ):

        clear_test_state()

        st.switch_page("pages/Evaluation.py")
