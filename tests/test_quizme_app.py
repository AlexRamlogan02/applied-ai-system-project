import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "QuizMe"))

from backend.documents import Document, DocumentFailure, Page, ProcessingResult
from backend.quiz import InsufficientEvidenceError
from backend.system import Citation, Difficulty, Option, Question, Quiz


class FakeUpload:
    name = "notes.pdf"

    def getvalue(self):
        return b"sample"


def quiz_fixture():
    quiz = Quiz()
    options = tuple(
        Option(f"Option {i}", f"Explanation {i}", (Citation("notes.pdf", 1),))
        for i in range(4)
    )
    for i in range(5):
        quiz.add_question(Question(f"Question {i + 1}?", options, 0, Difficulty.EASY))
    return quiz


class QuizMeAppTests(unittest.TestCase):
    def setUp(self):
        self.document = Document("notes.pdf", "content-id", (Page("notes.pdf", 1, "Notes"),))
        self.app = AppTest.from_file(str(ROOT / "QuizMe" / "app.py"))

    def test_quiz_flow_save_and_restart(self):
        processed = ProcessingResult((self.document,), ())
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}),
            patch("streamlit.file_uploader", return_value=[FakeUpload()]),
            patch("backend.documents.process_uploads", return_value=processed),
            patch("backend.retrieval.NotesIndex", return_value=object()),
            patch("backend.quiz.GeminiQuizModel"),
            patch("backend.quiz.generate_quiz", return_value=quiz_fixture()),
        ):
            app = self.app.run()
            self.assertFalse(app.exception)
            app.button[0].click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["page"], "quiz")
            self.assertEqual(app.subheader[0].value, "Question 1?")

            app.button[0].click().run()
            self.assertEqual(len(app.session_state["answers"]), 0)
            self.assertIn("Choose an answer", app.warning[0].value)

            for answer in (1, 0, 0, 0, 0):
                self.assertIsNone(app.radio[0].value)
                app.radio[0].set_value(answer)
                app.button[0].click().run()
                self.assertFalse(app.exception)

            self.assertEqual(app.session_state["page"], "results")
            self.assertEqual(app.session_state["result"].correct_count, 4)
            self.assertIn("Question 1", app.expander[0].label)
            self.assertTrue(any("Explanation 1" in item.value for item in app.markdown))
            app.button[0].click().run()
            self.assertEqual(app.session_state["history"].average(["content-id"]), 80)
            self.assertTrue(app.session_state["score_saved"])
            next(button for button in app.button if button.label == "New quiz with these notes").click().run()
            self.assertEqual(app.session_state["page"], "setup")
            self.assertTrue(any("80.0%" in item.value for item in app.markdown))
            next(button for button in app.button if button.label == "Upload different notes").click().run()
            self.assertFalse(app.session_state["reuse_notes"])
            self.assertEqual(app.session_state["history"].average(["content-id"]), 80)

    def test_partial_upload_requires_confirmation(self):
        processed = ProcessingResult(
            (self.document,), (DocumentFailure("bad.pdf", "The file could not be read."),)
        )
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}),
            patch("streamlit.file_uploader", return_value=[FakeUpload()]),
            patch("backend.documents.process_uploads", return_value=processed),
            patch("backend.retrieval.NotesIndex", return_value=object()),
            patch("backend.quiz.GeminiQuizModel"),
            patch("backend.quiz.generate_quiz", return_value=quiz_fixture()) as generate,
        ):
            app = self.app.run()
            app.button[0].click().run()
            self.assertEqual(app.session_state["page"], "setup")
            self.assertIn("bad.pdf", app.warning[0].value)
            generate.assert_not_called()
            next(button for button in app.button if button.label == "Continue with processed notes").click().run()
            self.assertEqual(app.session_state["page"], "quiz")
            generate.assert_called_once()

    def test_insufficient_evidence_keeps_upload_screen(self):
        processed = ProcessingResult((self.document,), ())
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}),
            patch("streamlit.file_uploader", return_value=[FakeUpload()]),
            patch("backend.documents.process_uploads", return_value=processed),
            patch("backend.retrieval.NotesIndex", return_value=object()),
            patch("backend.quiz.GeminiQuizModel"),
            patch("backend.quiz.generate_quiz", side_effect=InsufficientEvidenceError()),
        ):
            app = self.app.run()
            app.button[0].click().run()
            self.assertEqual(app.session_state["page"], "setup")
            self.assertIn("at least five questions", app.warning[0].value)
            self.assertFalse(app.exception)


if __name__ == "__main__":
    unittest.main()
