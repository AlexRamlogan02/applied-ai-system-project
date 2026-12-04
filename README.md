# Original Project - DocuBot

DocuBot is a documentation assistant with four modes: an ungrounded Gemini
response, retrieval-only results, retrieval-augmented generation (RAG), and
Quiz Me!. Its lexical retrieval ranks paragraphs by matching query words and
headings, but can miss answers expressed in different words.

# Quiz Me! - DocuBot Enhancement

## Summary

Quiz Me! is a terminal-based study mode that turns the project's documentation
into a five-question multiple-choice quiz. It helps users check their
understanding of the material and find the source of an answer they missed.

## Architecture Overview

The [system diagram](assets/diagrams/system.mmd) shows the flow from the
terminal and `docs/` through lexical retrieval to Gemini, which generates the
questions from retrieved passages. The application validates the response,
collects answers one at a time, and reports the score and sources for missed
questions. Automated tests check the workflow, while people can review
questions and answers against the cited documents. The
[architecture diagram](assets/diagrams/architecture.mmd) shows the
components in more detail.

## Setup Instructions

1. Install Python and obtain a Gemini API key from
   [Google AI Studio](https://aistudio.google.com/api-keys).
2. From the repository root, create and activate a virtual environment:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

   On Windows, use `.venv\Scripts\activate` instead.
3. Install dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```

4. Set `GEMINI_API_KEY` in your environment or put
   `GEMINI_API_KEY=your-key-here` in a local `.env` file, replacing the
   placeholder with your key. Do not commit the key.
5. Run the application from the repository root:

   ```bash
   python main.py
   ```

6. Select `4` for Quiz Me! and answer each question with A–D. Enter `q` to
   cancel. The application reads top-level Markdown and text files in `docs/`;
   retrieved passages are sent to Gemini, so do not include sensitive content.

## Sample Interactions

These excerpts are from one recorded terminal run in [output.md](output.md).
The user selected mode `4` and answered five generated questions. Feedback
appeared after the last answer; the final score was **4/5**.

| Gemini-generated question | User input | Result |
|---|---|---|
| Who is permitted to access the GET /api/users endpoint? | A) Any authenticated user | Incorrect; the application reported **B) Only administrators**, citing `API_REFERENCE.md`. |
| Which function is responsible for creating tokens in the authentication workflow? | B) generate_access_token | Correct; no missed-answer feedback was displayed. |
| Which environment variable determines the database connection? | C) DATABASE_URL | Correct; no missed-answer feedback was displayed. |

These are outputs from one run, not a guarantee of future quiz accuracy.
Verify generated answers against the cited documentation.

## Design Decisions

- **Existing lexical retrieval:** Reusing the index avoids an embedding model
  and its extra dependency and processing cost, but word matching can miss
  relevant material or overrepresent some sections.
- **One generation request:** Gemini receives retrieved passages and produces
  the five questions in one request. This limits calls and cost, but leaves
  question quality dependent on the selected passages and model output.
- **Fixed-length terminal quiz:** Five questions and local scoring keep the
  interaction simple. Invalid quizzes or insufficient evidence stop the quiz
  rather than presenting fewer questions.
- **Brief feedback:** The score, correct answer, and source are shown for
  missed questions without generated explanations. This avoids extra
  explanation generation, but users must consult the source for context.
- **Structural validation:** The application checks question format,
  duplicates, answers, and source filenames. It does not independently
  verify that an answer is factually supported.

## Testing Summary

- **What worked:** All 17 unit tests passed, including retrieval, quiz
  validation, terminal grading, cancellation, and unavailable-model cases.
  The recorded live run produced five questions and a 4/5 score with a
  source for the missed answer.
- **What did not work or remains unverified:** Tests mock Gemini and cannot
  establish the accuracy of generated questions. Lexical retrieval can miss
  relevant passages, and a valid source filename does not prove that the
  source supports an answer.
- **What we learned:** Both automated checks and human review of source
  material are needed; a well-formed AI response is not necessarily correct.

Run the unit tests from the repository root:

```bash
python -m unittest discover -s tests -p 'test_*.py'
```

## Reflection

This project reinforced the value of breaking an AI feature into retrieval,
generation, validation, and review rather than assuming the model will always
be correct. The full reflection is in [model_card.md](model_card.md).
