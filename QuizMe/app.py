import hashlib
import logging
import os

import streamlit as st
from dotenv import load_dotenv
from google.genai.errors import APIError
from httpx import HTTPError
from streamlit.errors import StreamlitSecretNotFoundError

from backend.documents import DocumentLimitError, Upload, process_uploads
from backend.quiz import GeminiQuizModel, InsufficientEvidenceError, QuizGenerationError, generate_quiz
from backend.retrieval import NotesIndex, chunk_documents
from backend.system import Difficulty, ScoreHistory

logger = logging.getLogger(__name__)

st.set_page_config(page_title="QuizMe", page_icon="📚")


def initialize_session():
    defaults = {
        "page": "setup",
        "history": ScoreHistory(),
        "documents": (),
        "index": None,
        "quiz": None,
        "answers": [],
        "result": None,
        "score_saved": False,
        "pending": None,
        "upload_version": 0,
        "quiz_version": 0,
        "reuse_notes": False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def api_key():
    load_dotenv()
    key = os.getenv("GEMINI_API_KEY")
    if key:
        return key
    try:
        return st.secrets.get("GEMINI_API_KEY")
    except StreamlitSecretNotFoundError:
        return None


def create_quiz(documents, difficulty, index=None):
    try:
        model = GeminiQuizModel(api_key=api_key())
    except ValueError:
        st.error("Set a valid GEMINI_API_KEY in your environment, .env, or Streamlit secrets.")
        return

    try:
        with st.spinner("Preparing notes and generating your quiz. This may take a few minutes."):
            if index is None:
                index = NotesIndex(chunk_documents(documents))
            progress = st.progress(0, text="Checking your notes and generating questions...")

            def update_progress(done, total):
                progress.progress(done / total, text=f"Processed {done} of {total} note sections")

            quiz = generate_quiz(index, difficulty, model, progress=update_progress)
            progress.empty()
    except InsufficientEvidenceError:
        st.warning("These notes did not support at least five questions. Try adding more notes.")
        return
    except QuizGenerationError:
        logger.error("Quiz generation failed: invalid model response.")
        st.error("The quiz could not be generated or checked. Please try again.")
        return
    except APIError as exc:
        logger.error("Gemini request failed: %s.", type(exc).__name__)
        st.error("Gemini could not complete the request. Check your API key, quota, and network, then try again.")
        return
    except (HTTPError, OSError, RuntimeError, ValueError) as exc:
        logger.error("Quiz preparation failed: %s.", type(exc).__name__)
        st.error("Could not prepare the notes or connect to the model. Check your connection and try again.")
        return

    st.session_state.documents = documents
    st.session_state.index = index
    st.session_state.quiz = quiz
    st.session_state.answers = []
    st.session_state.result = None
    st.session_state.score_saved = False
    st.session_state.pending = None
    st.session_state.quiz_version += 1
    st.session_state.page = "quiz"
    st.rerun()


def start_over():
    st.session_state.page = "setup"
    st.session_state.reuse_notes = False
    st.session_state.documents = ()
    st.session_state.index = None
    st.session_state.quiz = None
    st.session_state.answers = []
    st.session_state.result = None
    st.session_state.pending = None
    st.session_state.upload_version += 1


def upload_signature(files):
    return tuple((file.name, hashlib.sha256(file.getvalue()).hexdigest()) for file in files)


def setup_page():
    st.subheader("Create a study quiz")
    st.write("Upload your notes and choose a difficulty. QuizMe creates up to 20 questions from your material.")
    st.caption("PDF or PPTX · Up to 2 files and 110 pages/slides total · Selectable text only")
    st.caption("Relevant note passages are sent to Gemini. Avoid uploading sensitive information.")

    if st.session_state.reuse_notes:
        st.write("Using notes: " + ", ".join(document.name for document in st.session_state.documents))
        document_ids = [document.content_id for document in st.session_state.documents]
        average = st.session_state.history.average(document_ids)
        if average is not None:
            st.write(f"Average saved score for these notes: {average:.1f}%")
        difficulty = st.selectbox("Difficulty", list(Difficulty), format_func=lambda value: value.value)
        if st.button("Generate quiz", type="primary"):
            create_quiz(st.session_state.documents, difficulty, st.session_state.index)
        if st.button("Upload different notes"):
            start_over()
            st.rerun()
        return

    files = st.file_uploader(
        "Upload your notes",
        type=["pdf", "pptx"],
        accept_multiple_files=True,
        key=f"notes_upload_{st.session_state.upload_version}",
    )
    difficulty = st.selectbox("Difficulty", list(Difficulty), format_func=lambda value: value.value)
    signature = upload_signature(files)
    pending = st.session_state.pending
    if pending is not None and pending[0] != signature:
        st.session_state.pending = None
        pending = None

    if st.button("Generate quiz", type="primary", disabled=not files):
        st.session_state.pending = None
        try:
            with st.spinner("Reading your notes..."):
                processed = process_uploads([Upload(file.name, file.getvalue()) for file in files])
        except DocumentLimitError as exc:
            st.error(str(exc))
            return
        if processed.failures:
            st.session_state.pending = (signature, processed)
            pending = st.session_state.pending
        elif processed.documents:
            create_quiz(processed.documents, difficulty)
            return

    if pending is not None:
        processed = pending[1]
        for failure in processed.failures:
            st.warning(f"{failure.name}: {failure.reason}")
        if processed.documents:
            st.info("You can continue with the successfully processed notes.")
            if st.button("Continue with processed notes"):
                create_quiz(processed.documents, difficulty)
        else:
            st.error("No notes could be processed. Upload another file and try again.")


def quiz_page():
    quiz = st.session_state.quiz
    questions = quiz.get_questions()
    position = len(st.session_state.answers)
    question = questions[position]
    st.caption(f"Question {position + 1} of {len(questions)}")
    st.progress(position / len(questions))
    st.subheader(question.text)
    with st.form(key=f"question_form_{st.session_state.quiz_version}_{position}"):
        answer = st.radio(
            "Choose one answer",
            range(len(question.options)),
            index=None,
            format_func=lambda choice: question.options[choice].text,
            key=f"answer_{st.session_state.quiz_version}_{position}",
        )
        submitted = st.form_submit_button("Submit answer", type="primary")
    if submitted:
        if answer is None:
            st.warning("Choose an answer before continuing.")
            return
        st.session_state.answers = [*st.session_state.answers, answer]
        if len(st.session_state.answers) == len(questions):
            st.session_state.result = quiz.grade(st.session_state.answers)
            st.session_state.page = "results"
        st.rerun()


def results_page():
    result = st.session_state.result
    document_ids = [document.content_id for document in st.session_state.documents]
    st.subheader("Quiz results")
    st.metric("Score", f"{result.correct_count}/{len(result.questions)} ({result.percentage:.0f}%)")
    st.caption("AI-generated questions and explanations can contain errors. Check the cited notes.")
    average = st.session_state.history.average(document_ids)
    if average is not None:
        st.write(f"Average saved score for these notes: {average:.1f}%")
    if st.session_state.score_saved:
        st.success("Score saved for this session.")
    elif st.button("Save score"):
        st.session_state.history.save(document_ids, result)
        st.session_state.score_saved = True
        st.rerun()

    missed = [(i, item) for i, item in enumerate(result.questions, 1) if not item.is_correct]
    st.subheader("Review missed questions")
    if not missed:
        st.success("You answered every question correctly!")
    for number, item in missed:
        with st.expander(f"Question {number}: {item.question_text}", expanded=True):
            st.write(f"Your answer: {item.explanations[item.selected_index].text}")
            st.write(f"Correct answer: {item.correct_answer}")
            for option in item.explanations:
                st.write(f"{option.text}: {option.explanation}")
                citations = ", ".join(f"{c.document}, page/slide {c.page_or_slide}" for c in option.citations)
                st.caption(f"Source: {citations}")
    with st.expander("See all correct answers"):
        for number, item in enumerate(result.questions, 1):
            st.write(f"{number}. {item.question_text} — {item.correct_answer}")

    if st.button("New quiz with these notes", type="primary"):
        st.session_state.reuse_notes = True
        st.session_state.page = "setup"
        st.rerun()
    if st.button("Upload different notes"):
        start_over()
        st.rerun()


initialize_session()
st.title("QuizMe")
if st.session_state.page == "setup":
    setup_page()
elif st.session_state.page == "quiz":
    quiz_page()
elif st.session_state.page == "results":
    results_page()
