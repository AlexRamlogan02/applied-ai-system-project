# Original Project - DocuBot

DocuBot was a documentation assistant that answered developer questions about a codebase. It offered three modes: an ungrounded Gemini response, retrieval-only results, and retrieval-augmented generation (RAG) using documentation snippets. Its lexical retrieval ranked paragraphs by matching query words and headings, but could miss answers expressed in different words.

# QuizMe - RAG Quiz Generator

QuizMe is a Python and Streamlit study application that uses Gemini to generate multiple-choice quizzes from uploaded notes. Students can upload up to two text-based PDF or PPTX files, with a combined limit of 110 pages or slides, and select a difficulty. The application generates 5–20 questions based on the available evidence, or explains that more material is needed if fewer than five questions are supported.

After completing a quiz, students will see their score and correct answers, with cited explanations for each option on missed questions. They can optionally save scores for the current session and view their average for the same set of documents.

# Architecture Overview

The [system diagram](assets/diagrams/system.mmd) shows how notes are processed, chunked, and indexed for retrieval. Gemini generates candidate questions from retrieved passages, and an automated evaluator checks that the correct answers and explanations for all options are supported by the notes before a quiz is presented.

The diagram also includes session-only score storage, operational logging, unit tests with mocked Gemini responses, and human review of sample quiz quality.

## Setup Instructions

The backend processes selectable text from PDFs and PPTX files, creates a local
semantic index, and uses `gemini-3.5-flash-lite` to generate and check quiz
questions against retrieved notes. External source lookup has been deferred; explanations use only
the uploaded notes. Automated evidence checks can make mistakes and do not
guarantee accuracy.

1. Install Python and obtain a Gemini API key from [Google AI Studio](https://aistudio.google.com/api-keys).
2. From the repository root, create and activate a virtual environment:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

   On Windows, activate it with `.venv\Scripts\activate` instead.
3. Install dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```
4. If you do not already have a `.env` file, create one from [.env.example](.env.example):

   ```bash
   cp .env.example .env
   ```

   On Windows, use `copy .env.example .env`. Replace the placeholder with your key, or set `GEMINI_API_KEY` in your environment or Streamlit secrets. Never commit your real key.
5. Start the app from the repository root:

   ```bash
   python -m streamlit run QuizMe/app.py
   ```
6. Upload up to two PDFs or PPTX files with a combined maximum of 110 pages or slides, select a difficulty, and generate a quiz. Answer each question, review the results, and optionally save your score before generating another quiz.

The first use downloads the local embedding model `sentence-transformers/all-MiniLM-L6-v2`. Embeddings are computed locally, but retrieved notes and quiz candidates are sent to Gemini for generation and validation; avoid uploading sensitive material. Documents, quizzes, and saved-score averages are kept only for the current Streamlit session.

## Sample Interactions

These are excerpts from [responses.md](responses.md). The app cited `CEN4010+-+SWE-1+-+Software+Engineering.pdf` as the source; the selected difficulty was not recorded. The explanations are AI outputs and should be checked against the original notes.

### Example 1

- **Quiz question:** What does step 1 of the Lesson Plan represent?
- **Student answer:** SWE Concepts
- **App feedback:** The correct answer is **Business Demand**. Step 1 involves documents, data, workflow, pain point, and desired value; SWE Concepts is listed as step 3.
- **Source cited by app:** Page 6.

### Example 2

- **Quiz question:** What is AI able to accelerate during the development phase when developers provide constraints and review the result?
- **Student answer:** Historical data collection
- **App feedback:** The correct answer is **Bounded implementation work**. AI can accelerate bounded implementation work when developers provide constraints and review the result.
- **Source cited by app:** Page 30.

### Example 3

- **Quiz question:** What can AI help teams explore and critique during the design phase before implementation commitments are made?
- **Student answer:** Operational failure signals
- **App feedback:** The correct answer is **Candidate designs**. AI can help teams explore and critique candidate designs before they become implementation commitments.
- **Source cited by app:** Page 29.

## Design Decisions

- **Streamlit and Python:** A single local application keeps the interface and backend easy to run, without a separate API server.
- **Local semantic retrieval:** Notes are chunked and embedded locally so the application can retrieve relevant passages for Gemini. The embedding model requires an initial download and adds local processing time.
- **Evidence checks and citations:** The app asks Gemini to generate and check questions against retrieved notes, then displays document references for missed answers. These checks improve traceability but can still miss incorrect or unsupported claims.
- **Text-only, session-only MVP:** PDFs and PPTX files cover common class notes, but image-based content is not extracted. Keeping notes and scores in session state avoids persistent storage, but they are lost when the session ends.
- **Note-only explanations:** External source lookup is deferred, reducing complexity and dependence on outside sources, but limiting explanations to the available notes.

## Testing Summary

- **What worked:** The recorded interaction in [responses.md](responses.md) includes generated questions, correct answers, explanations for missed choices, and page citations. Automated tests passed for document processing, retrieval, scoring, quiz flow, and score saving; Gemini responses were mocked in those tests.
- **What did not work well:** The recorded review identified repeated questions, potentially missing context from images in slides, and unclear formatting or answer choices that were too similar.
- **What we learned:** A citation and an automated evidence check do not prove a question is clear or correct. Reviewing generated questions against the original notes remains important.

**Human review:** I reviewed one 20-question quiz generated from software
engineering notes:

| Test input | Evaluation criteria | Result |
|---|---|---|
| Questions 3 and 8: product boundary | Questions should cover distinct material. | Fail — both ask the same question and have the same answer. |
| Questions 9 and 10: planning and historical data | Questions should cover distinct material. | Fail — both test the same relationship in reverse. |
| Question 18: AI tasks in design | Answer choices should be unambiguous. | Needs improvement — “Find gaps” could reasonably apply to design as well as testing. |
| Question 11: bounded implementation work | Explanations should clarify the answer. | Needs improvement — the explanation largely restates the answer. |
| Question 7: lesson plan | Missed-answer feedback should display a source. | Pass — the feedback includes a PDF and page reference. |

The [full output and review](output.md) record these observations. The source
notes have not been independently checked to confirm answer or citation accuracy.

Run the QuizMe tests with:

```bash
python -m unittest discover -s tests -p 'test_quizme*.py'
```

## Reflection

This project taught me how to plan and draft an AI application, manage API
tokens responsibly, and review its output rather than assuming it is correct.
My responsible-AI reflection is in [model_card.md](model_card.md).

## QuizMe backend API

The following illustrates the backend API; use actual PDF or PPTX bytes in
place of `file_bytes`:

```python
from QuizMe.backend.documents import Upload, process_uploads
from QuizMe.backend.quiz import GeminiQuizModel, generate_quiz
from QuizMe.backend.retrieval import NotesIndex, chunk_documents
from QuizMe.backend.system import Difficulty, ScoreHistory

processed = process_uploads([Upload("notes.pdf", file_bytes)])
# Display processed.failures to the user before continuing.
if not processed.documents:
    raise ValueError("No documents could be processed.")
index = NotesIndex(chunk_documents(processed.documents))
quiz = generate_quiz(index, Difficulty.MEDIUM, GeminiQuizModel())
result = quiz.grade([0] * len(quiz.get_questions()))  # Example option indices.
history = ScoreHistory()
document_ids = [document.content_id for document in processed.documents]
history.save(document_ids, result)
print(result.percentage, history.average(document_ids))
```

The app keeps the index and `ScoreHistory` in Streamlit session state to reuse
them between interactions. `generate_quiz` raises `InsufficientEvidenceError` when
fewer than five questions pass the checks; API and parsing errors are surfaced
instead of producing a quiz. Generation time depends on document size and API
latency, so the 30-second target is not guaranteed. Run backend unit tests with
`python -m unittest discover -s tests -p 'test_quizme*.py'`.
