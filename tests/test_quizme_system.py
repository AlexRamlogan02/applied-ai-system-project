import unittest

from QuizMe.backend.system import (
    Citation,
    Difficulty,
    Option,
    Question,
    Quiz,
    ScoreHistory,
)


def make_question(correct_index=0):
    citation = Citation("notes.pdf", 1)
    options = tuple(
        Option(f"Option {i}", f"Explanation {i}", (citation,))
        for i in range(4)
    )
    return Question("Question?", options, correct_index, Difficulty.EASY)


def make_quiz(count=5):
    quiz = Quiz()
    for _ in range(count):
        quiz.add_question(make_question())
    return quiz


class QuizMeSystemTests(unittest.TestCase):
    def test_scoring_matches_answers_to_their_own_question(self):
        quiz = Quiz()
        for correct_index in (0, 1, 2, 3, 0):
            quiz.add_question(make_question(correct_index))

        result = quiz.grade([1, 0, 2, 3, 0])
        self.assertEqual(result.correct_count, 3)
        self.assertEqual(result.percentage, 60)
        self.assertEqual(quiz.score([1, 0, 2, 3, 0]), 3)
        self.assertEqual(result.questions[0].correct_answer, "Option 0")
        self.assertEqual(len(result.questions[0].explanations), 4)
        self.assertEqual(result.questions[2].explanations, ())

    def test_quiz_requires_five_to_twenty_questions_and_complete_answers(self):
        with self.assertRaises(ValueError):
            make_quiz(4).grade([0] * 4)
        quiz = make_quiz(20)
        self.assertEqual(quiz.score([0] * 20), 20)
        with self.assertRaises(ValueError):
            quiz.add_question(make_question())
        for answers in ([0] * 19, [0] * 19 + [None], [0] * 19 + [4]):
            with self.subTest(answers=answers), self.assertRaises(ValueError):
                quiz.grade(answers)

    def test_questions_require_distinct_options_and_note_citations(self):
        with self.assertRaises(ValueError):
            Citation("notes.pdf", 0)
        with self.assertRaises(ValueError):
            Option("A", "Explanation", ())
        question = make_question()
        with self.assertRaises(ValueError):
            Question("Question?", (question.options[0],) * 4, 0, Difficulty.EASY)
        with self.assertRaises(ValueError):
            Question("Question?", question.options, 4, Difficulty.EASY)

    def test_saved_averages_are_per_document_set_and_per_quiz(self):
        history = ScoreHistory()
        first = make_quiz(5).grade([0, 0, 0, 0, 0])
        second = make_quiz(10).grade([0] * 5 + [1] * 5)
        history.save(["doc-b", "doc-a"], first)
        history.save(["doc-a", "doc-b"], second)
        self.assertEqual(history.average(["doc-a", "doc-b"]), 75)
        self.assertIsNone(history.average(["doc-a"]))
        with self.assertRaises(ValueError):
            history.average(["doc-a", "doc-a"])


if __name__ == "__main__":
    unittest.main()
