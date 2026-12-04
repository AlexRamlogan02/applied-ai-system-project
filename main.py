"""
CLI runner for the DocuBot tinker activity.

Supports four modes:
1. Naive LLM generation over all docs (Phase 0)
2. Retrieval only (Phase 1)
3. RAG: retrieval plus LLM generation (Phase 2)
4. Quiz Me!: a five-question quiz grounded in retrieved docs
"""

from dotenv import load_dotenv
load_dotenv()

from docubot import DocuBot
from llm_client import GeminiClient
from dataset import SAMPLE_QUERIES
from quiz import generate_quiz


def try_create_llm_client():
    """
    Tries to create a GeminiClient.
    Returns (llm_client, has_llm: bool).
    """
    try:
        client = GeminiClient()
        return client, True
    except RuntimeError as exc:
        print("Warning: LLM features are disabled.")
        print(f"Reason: {exc}")
        print("You can still run retrieval only mode.\n")
        return None, False


def choose_mode(has_llm):
    """
    Asks the user which mode to run.
    Returns the selected mode or "q".
    """
    print("Choose a mode:")
    if has_llm:
        print("  1) Naive LLM over full docs (no retrieval)")
    else:
        print("  1) Naive LLM over full docs (unavailable, no GEMINI_API_KEY)")
    print("  2) Retrieval only (no LLM)")
    if has_llm:
        print("  3) RAG (retrieval + LLM)")
    else:
        print("  3) RAG (unavailable, no GEMINI_API_KEY)")
    if has_llm:
        print("  4) Quiz Me! (retrieval + LLM)")
    else:
        print("  4) Quiz Me! (unavailable, no GEMINI_API_KEY)")
    print("  q) Quit")

    choice = input("Enter choice: ").strip().lower()
    return choice


def get_query_or_use_samples():
    """
    Ask the user if they want to run all sample queries or a single custom query.

    Returns:
        queries: list of strings
        label: short description of the source of queries
    """
    print("\nPress Enter to run built in sample queries.")
    custom = input("Or type a single custom query: ").strip()

    if custom:
        return [custom], "custom query"
    else:
        return SAMPLE_QUERIES, "sample queries"


def run_naive_llm_mode(bot, has_llm):
    """
    Mode 1:
    Naive LLM generation over the full docs corpus.
    """
    if not has_llm or bot.llm_client is None:
        print("\nNaive LLM mode is not available (no GEMINI_API_KEY).\n")
        return

    queries, label = get_query_or_use_samples()
    print(f"\nRunning naive LLM mode on {label}...\n")

    all_text = bot.full_corpus_text()

    for query in queries:
        print("=" * 60)
        print(f"Question: {query}\n")
        answer = bot.llm_client.naive_answer_over_full_docs(query, all_text)
        print("Answer:")
        print(answer)
        print()


def run_retrieval_only_mode(bot):
    """
    Mode 2:
    Retrieval only answers. No LLM involved.
    """
    queries, label = get_query_or_use_samples()
    print(f"\nRunning retrieval only mode on {label}...\n")

    for query in queries:
        print("=" * 60)
        print(f"Question: {query}\n")
        answer = bot.answer_retrieval_only(query)
        print("Retrieved snippets:")
        print(answer)
        print()


def run_rag_mode(bot, has_llm):
    """
    Mode 3:
    Retrieval plus LLM generation.
    """
    if not has_llm or bot.llm_client is None:
        print("\nRAG mode is not available (no GEMINI_API_KEY).\n")
        return

    queries, label = get_query_or_use_samples()
    print(f"\nRunning RAG mode on {label}...\n")

    for query in queries:
        print("=" * 60)
        print(f"Question: {query}\n")
        answer = bot.answer_rag(query)
        print("Answer:")
        print(answer)
        print()


def run_quiz_mode(bot, has_llm):
    """Generate a quiz, collect answers, and review missed questions."""
    if not has_llm or bot.llm_client is None:
        print("\nQuiz Me! mode is not available (no GEMINI_API_KEY).\n")
        return

    print("\nGenerating a quiz from the documentation...\n")
    try:
        questions = generate_quiz(bot)
    except (RuntimeError, ValueError) as exc:
        print(f"Unable to start Quiz Me!: {exc}\n")
        return

    answers = []
    for number, question in enumerate(questions, 1):
        print(f"Question {number}/5: {question.question}")
        for letter, option in zip("ABCD", question.options):
            print(f"  {letter}) {option}")
        while True:
            answer = input("Your answer (A-D, or q to cancel): ").strip().upper()
            if answer == "Q":
                print("\nQuiz cancelled.\n")
                return
            if answer in ("A", "B", "C", "D"):
                answers.append(answer)
                break
            print("Please enter A, B, C, D, or q to cancel.")
        print()

    correct = sum(
        answer == question.correct_answer
        for answer, question in zip(answers, questions)
    )
    print(f"Score: {correct}/5")
    for number, (answer, question) in enumerate(zip(answers, questions), 1):
        if answer != question.correct_answer:
            correct_option = question.options[ord(question.correct_answer) - ord("A")]
            print(f"\nQuestion {number}: {question.question}")
            print(f"Your answer: {answer}) {question.options[ord(answer) - ord('A')]}")
            print(f"Correct answer: {question.correct_answer}) {correct_option}")
            print(f"Source: {question.source}")
    print()


def main():
    print("DocuBot Tinker Activity")
    print("=======================\n")

    llm_client, has_llm = try_create_llm_client()
    bot = DocuBot(llm_client=llm_client)

    while True:
        choice = choose_mode(has_llm)

        if choice == "q":
            print("\nGoodbye.")
            break
        elif choice == "1":
            run_naive_llm_mode(bot, has_llm)
        elif choice == "2":
            run_retrieval_only_mode(bot)
        elif choice == "3":
            run_rag_mode(bot, has_llm)
        elif choice == "4":
            run_quiz_mode(bot, has_llm)
        else:
            print("\nUnknown choice. Please pick 1, 2, 3, 4, or q.\n")


if __name__ == "__main__":
    main()
