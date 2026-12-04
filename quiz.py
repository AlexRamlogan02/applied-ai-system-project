"""Generate and validate a documentation-grounded multiple-choice quiz."""

import json
from dataclasses import dataclass


@dataclass(frozen=True)
class QuizQuestion:
    question: str
    options: tuple[str, ...]
    correct_answer: str
    source: str


def generate_quiz(bot):
    """Return exactly five valid questions or raise an informative error."""
    if bot.llm_client is None:
        raise RuntimeError("Quiz Me! requires a Gemini client.")
    snippets = bot.retrieve_quiz_snippets()
    if not snippets:
        raise ValueError("No documentation passages were found. Add .md or .txt files to docs/.")

    raw = bot.llm_client.generate_quiz(snippets)
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as exc:
        raise ValueError("Gemini returned invalid quiz JSON.") from exc

    if not isinstance(data, dict) or not isinstance(data.get("insufficient_evidence"), bool):
        raise ValueError("Gemini returned an invalid quiz response.")
    if data["insufficient_evidence"]:
        raise ValueError("The documentation did not provide enough evidence for five questions.")
    questions = data.get("questions")
    if not isinstance(questions, list) or len(questions) != 5:
        raise ValueError("Gemini did not generate exactly five questions.")

    sources = {filename for filename, _ in snippets}
    result = []
    seen_questions = set()
    for item in questions:
        if not isinstance(item, dict):
            raise ValueError("Gemini returned an invalid question.")
        question = item.get("question")
        options = item.get("options")
        answer = item.get("correct_answer")
        source = item.get("source")
        if not isinstance(question, str) or not question.strip():
            raise ValueError("Gemini returned a question without text.")
        if (
            not isinstance(options, list)
            or len(options) != 4
            or any(not isinstance(option, str) or not option.strip() for option in options)
            or len({" ".join(option.split()).casefold() for option in options}) != 4
        ):
            raise ValueError("Each question must have four distinct answer choices.")
        if not isinstance(answer, str) or answer not in ("A", "B", "C", "D"):
            raise ValueError("Gemini returned an invalid correct answer.")
        if not isinstance(source, str) or source not in sources:
            raise ValueError("Gemini returned a source outside the retrieved passages.")
        normalized = " ".join(question.split()).casefold()
        if normalized in seen_questions:
            raise ValueError("Gemini returned duplicate questions.")
        seen_questions.add(normalized)
        result.append(QuizQuestion(
            question.strip(), tuple(option.strip() for option in options), answer, source
        ))
    return result
