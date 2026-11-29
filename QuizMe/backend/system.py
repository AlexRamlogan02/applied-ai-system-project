from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional, Sequence, Tuple


class Difficulty(Enum):
    EASY = "Easy"
    MEDIUM = "Medium"
    HARD = "Hard"


@dataclass(frozen=True)
class Citation:
    """A reference to a one-based PDF page or PowerPoint slide."""

    document: str
    page_or_slide: int

    def __post_init__(self) -> None:
        if not self.document.strip():
            raise ValueError("A citation must identify its document.")
        if type(self.page_or_slide) is not int or self.page_or_slide < 1:
            raise ValueError("A citation must have a positive page or slide number.")


@dataclass(frozen=True)
class Option:
    text: str
    explanation: str
    citations: Tuple[Citation, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "citations", tuple(self.citations))
        if not self.text.strip() or not self.explanation.strip():
            raise ValueError("Each option needs text and an explanation.")
        if not self.citations or not all(isinstance(c, Citation) for c in self.citations):
            raise ValueError("Each option needs at least one document citation.")


@dataclass(frozen=True)
class Question:
    text: str
    options: Tuple[Option, ...]
    correct_index: int
    difficulty: Difficulty

    def __post_init__(self) -> None:
        object.__setattr__(self, "options", tuple(self.options))
        if not self.text.strip():
            raise ValueError("A question needs text.")
        if len(self.options) != 4 or not all(isinstance(o, Option) for o in self.options):
            raise ValueError("A question must have four options.")
        if len({option.text.strip().casefold() for option in self.options}) != 4:
            raise ValueError("Question options must be distinct.")
        if type(self.correct_index) is not int or not 0 <= self.correct_index < 4:
            raise ValueError("The correct option index must be between 0 and 3.")
        if not isinstance(self.difficulty, Difficulty):
            raise ValueError("A question must have a valid difficulty.")


@dataclass(frozen=True)
class QuestionResult:
    question_text: str
    selected_index: int
    correct_index: int
    correct_answer: str
    # Explanations are only shown for incorrectly answered questions.
    explanations: Tuple[Option, ...]

    @property
    def is_correct(self) -> bool:
        return self.selected_index == self.correct_index


@dataclass(frozen=True)
class QuizResult:
    questions: Tuple[QuestionResult, ...]

    @property
    def correct_count(self) -> int:
        return sum(question.is_correct for question in self.questions)

    @property
    def percentage(self) -> float:
        return 100 * self.correct_count / len(self.questions)


class Quiz:
    def __init__(self) -> None:
        self._questions: List[Question] = []

    def add_question(self, question: Question) -> None:
        if not isinstance(question, Question):
            raise TypeError("Only Question objects can be added to a quiz.")
        if len(self._questions) >= 20:
            raise ValueError("A quiz cannot have more than 20 questions.")
        self._questions.append(question)

    def get_questions(self) -> Tuple[Question, ...]:
        return tuple(self._questions)

    def grade(self, answers: Sequence[int]) -> QuizResult:
        """Grade option indices in question order, requiring a complete quiz."""
        if len(self._questions) < 5:
            raise ValueError("A quiz needs at least 5 questions.")
        if len(answers) != len(self._questions):
            raise ValueError("An answer is required for every question.")
        if any(type(answer) is not int or not 0 <= answer < 4 for answer in answers):
            raise ValueError("Each answer must be an option index between 0 and 3.")

        results = []
        for question, selected in zip(self._questions, answers):
            results.append(
                QuestionResult(
                    question_text=question.text,
                    selected_index=selected,
                    correct_index=question.correct_index,
                    correct_answer=question.options[question.correct_index].text,
                    explanations=question.options if selected != question.correct_index else (),
                )
            )
        return QuizResult(tuple(results))

    def score(self, answers: Sequence[int]) -> int:
        return self.grade(answers).correct_count


class ScoreHistory:
    """In-memory saved quiz percentages, grouped by document content IDs."""

    def __init__(self) -> None:
        self._scores: Dict[Tuple[str, ...], List[float]] = {}

    @staticmethod
    def _document_key(document_ids: Sequence[str]) -> Tuple[str, ...]:
        if not 1 <= len(document_ids) <= 2 or any(
            not isinstance(document_id, str) or not document_id.strip()
            for document_id in document_ids
        ):
            raise ValueError("Provide one or two non-empty document content IDs.")
        if len(set(document_ids)) != len(document_ids):
            raise ValueError("Document content IDs must be distinct.")
        return tuple(sorted(document_ids))

    def save(self, document_ids: Sequence[str], result: QuizResult) -> None:
        key = self._document_key(document_ids)
        if not isinstance(result, QuizResult) or not result.questions:
            raise ValueError("A completed quiz result is required.")
        self._scores.setdefault(key, []).append(result.percentage)

    def average(self, document_ids: Sequence[str]) -> Optional[float]:
        scores = self._scores.get(self._document_key(document_ids))
        return sum(scores) / len(scores) if scores else None
