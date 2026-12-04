import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpx

from docubot import DocuBot
from llm_client import GeminiClient
from main import choose_mode, main, run_quiz_mode
from quiz import generate_quiz


def quiz_response():
    return {
        "insufficient_evidence": False,
        "questions": [
            {
                "question": f"Question {number}?",
                "options": ["First", "Second", "Third", "Fourth"],
                "correct_answer": "B",
                "source": "notes.md",
            }
            for number in range(1, 6)
        ],
    }


class FakeClient:
    def __init__(self, response):
        self.response = response
        self.snippets = None

    def generate_quiz(self, snippets):
        self.snippets = snippets
        return self.response


def make_bot(response):
    client = FakeClient(response)
    with patch.object(DocuBot, "load_documents", return_value=[
        ("notes.md", "# Notes\n\nFirst topic details.\n\nSecond topic details."),
    ]):
        return DocuBot(llm_client=client)


class QuizTests(unittest.TestCase):
    def test_retrieval_covers_actual_documents_and_uses_retriever(self):
        docs = Path(__file__).resolve().parents[1] / "docs"
        bot = DocuBot(docs_folder=str(docs))
        with patch.object(bot, "retrieve", wraps=bot.retrieve) as retrieve:
            snippets = bot.retrieve_quiz_snippets()
        self.assertTrue(retrieve.called)
        self.assertEqual(
            {name for name, _ in snippets},
            {"AUTH.md", "API_REFERENCE.md", "DATABASE.md", "SETUP.md"},
        )
        self.assertEqual(len(snippets), len(set(snippets)))
        for name in {name for name, _ in snippets}:
            self.assertLessEqual(sum(source == name for source, _ in snippets), 3)

    def test_generates_five_questions_from_retrieved_passages(self):
        bot = make_bot(json.dumps(quiz_response()))
        questions = generate_quiz(bot)
        self.assertEqual(len(questions), 5)
        self.assertEqual(questions[0].correct_answer, "B")
        self.assertEqual(questions[0].source, "notes.md")
        self.assertTrue(bot.llm_client.snippets)

    def test_no_passages_stops_before_model_call(self):
        client = FakeClient("{}")
        with patch.object(DocuBot, "load_documents", return_value=[]):
            bot = DocuBot(llm_client=client)
        with self.assertRaisesRegex(ValueError, "No documentation passages"):
            generate_quiz(bot)
        self.assertIsNone(client.snippets)

    def test_plain_text_without_headings_is_retrievable(self):
        with patch.object(DocuBot, "load_documents", return_value=[
            ("notes.txt", "Tokens are signed by a secret.\n\nClients refresh tokens."),
        ]):
            snippets = DocuBot().retrieve_quiz_snippets()
        self.assertTrue(snippets)
        self.assertTrue(all(source == "notes.txt" for source, _ in snippets))

    def test_rejects_insufficient_invalid_or_unsupported_quizzes(self):
        cases = []
        cases.append(('not JSON', "invalid quiz JSON"))
        cases.append((json.dumps({"insufficient_evidence": True, "questions": []}), "enough evidence"))
        short = quiz_response()
        short["questions"].pop()
        cases.append((json.dumps(short), "exactly five"))
        duplicate = quiz_response()
        duplicate["questions"][1]["question"] = "  question 1? "
        cases.append((json.dumps(duplicate), "duplicate questions"))
        invalid_options = quiz_response()
        invalid_options["questions"][0]["options"][1] = "first"
        cases.append((json.dumps(invalid_options), "distinct answer choices"))
        invalid_answer = quiz_response()
        invalid_answer["questions"][0]["correct_answer"] = "E"
        cases.append((json.dumps(invalid_answer), "invalid correct answer"))
        invalid_source = quiz_response()
        invalid_source["questions"][0]["source"] = "other.md"
        cases.append((json.dumps(invalid_source), "source outside"))
        for response, message in cases:
            with self.subTest(message=message):
                with self.assertRaisesRegex(ValueError, message):
                    generate_quiz(make_bot(response))

    def test_terminal_grades_only_after_last_answer_and_reviews_misses(self):
        bot = make_bot(json.dumps(quiz_response()))
        output = io.StringIO()
        answers = iter(["invalid", "a", "b", "b", "b", "b"])

        def answer_input(prompt):
            output.write(prompt)
            self.assertNotIn("Correct answer:", output.getvalue())
            return next(answers)

        with patch("builtins.input", side_effect=answer_input), redirect_stdout(output):
            run_quiz_mode(bot, True)
        text = output.getvalue()
        self.assertIn("Please enter A, B, C, D", text)
        self.assertIn("Score: 4/5", text)
        self.assertIn("Your answer: A) First", text)
        self.assertIn("Correct answer: B) Second", text)
        self.assertIn("Source: notes.md", text)
        self.assertEqual(text.count("Correct answer:"), 1)

    def test_cancel_and_generation_failure_do_not_show_a_score(self):
        for response, answer, expected in (
            (json.dumps(quiz_response()), "q", "Quiz cancelled"),
            ("invalid", None, "Unable to start Quiz Me!"),
        ):
            with self.subTest(expected=expected):
                output = io.StringIO()
                with patch("builtins.input", return_value=answer), redirect_stdout(output):
                    run_quiz_mode(make_bot(response), True)
                self.assertIn(expected, output.getvalue())
                self.assertNotIn("Score:", output.getvalue())

    def test_mode_is_unavailable_without_client(self):
        output = io.StringIO()
        with patch("builtins.input", return_value="4"), redirect_stdout(output):
            self.assertEqual(choose_mode(False), "4")
            run_quiz_mode(make_bot("{}"), False)
        self.assertIn("4) Quiz Me! (unavailable", output.getvalue())
        self.assertIn("Quiz Me! mode is not available", output.getvalue())

    def test_menu_runs_quiz_and_returns_to_menu(self):
        bot = make_bot(json.dumps(quiz_response()))
        output = io.StringIO()
        with (
            patch("main.try_create_llm_client", return_value=(bot.llm_client, True)),
            patch("main.DocuBot", return_value=bot),
            patch("builtins.input", side_effect=["4", "b", "b", "b", "b", "b", "q"]),
            redirect_stdout(output),
        ):
            main()
        self.assertIn("Score: 5/5", output.getvalue())
        self.assertNotIn("Correct answer:", output.getvalue())
        self.assertIn("Goodbye.", output.getvalue())

    def test_gemini_request_is_single_json_call_and_network_errors_are_visible(self):
        with patch.dict("os.environ", {"GEMINI_API_KEY": "test-key"}), \
                patch("llm_client.genai.Client") as client_class:
            client = GeminiClient()
            generate = client_class.return_value.models.generate_content
            generate.return_value = SimpleNamespace(text='{"questions": []}')
            response = client.generate_quiz([("notes.md", "A source passage.")])
            self.assertEqual(response, '{"questions": []}')
            generate.assert_called_once()
            self.assertEqual(generate.call_args.kwargs["config"]["response_mime_type"], "application/json")
            self.assertIn("File: notes.md", generate.call_args.kwargs["contents"])
            generate.side_effect = httpx.ConnectError("network unavailable")
            with self.assertRaisesRegex(RuntimeError, "network unavailable"):
                client.generate_quiz([("notes.md", "A source passage.")])


if __name__ == "__main__":
    unittest.main()
