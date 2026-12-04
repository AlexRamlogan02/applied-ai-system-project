# DocuBot Model Card

## 1. System Overview

DocuBot helps developers explore a small collection of documentation and
compare ungrounded generation, retrieval, and retrieval-augmented generation
(RAG). Quiz Me! also uses retrieved passages to generate a five-question
multiple-choice quiz. The documents describe a sample application; they are not
themselves a running backend.

Inputs are a question or quiz answers, Markdown or text files in the docs folder,
and, for LLM modes, a Gemini API key. Outputs include generated answers,
retrieved passages with filenames, quiz results, or a refusal when retrieval
finds no qualifying passage.

## 2. Retrieval Design

DocuBot builds an inverted index from normalized words to filenames. It
lowercases words, removes common filler words, splits identifier components,
and applies simple suffix normalization. Candidate documents must contain all
meaningful query words.

Documents are split into paragraphs. A paragraph and its headings must match
at least half the query words and at least two when the query has two or more;
at least one word must match the paragraph itself. Results are ranked by
overlap, heading matches, and word specificity. Retrieval-only mode returns
one paragraph by default; RAG uses up to three.

This design is simple and requires no embedding model, but lexical matching
can miss synonyms or select text that shares words without answering the
question.

## 3. Use of the LLM (Gemini)

- **Naive mode:** Calls Gemini with the question only. Despite the mode name,
  the current implementation ignores the supplied documentation text.
- **Retrieval only:** Returns a source paragraph without calling Gemini.
- **RAG:** Retrieves passages and calls Gemini only if there are matches.
  The prompt asks it to use only those passages, refuse when evidence is
  insufficient, and mention source files.
- **Quiz Me!:** Uses section-based retrieval seeds to select passages across
  the docs, then asks Gemini for five questions and source filenames in one
  request. The app checks the response structure and source names, but does
  not independently verify factual support. It displays the score and correct
  answers and sources for missed questions after the quiz.

The configured model is `gemini-3.1-flash-lite`. Prompt instructions and
citations improve traceability but do not guarantee a correct answer.

## 4. Experiments and Comparisons

The following observations are from [NOTES.md](NOTES.md). Not every question
was tested in every mode; differently worded questions are identified.

| Question | Naive mode | Retrieval only | RAG |
|---|---|---|---|
| Where is the auth token generated? | Asked for context and gave general advice; missed the documented function. | Returned the token-generation paragraph from `AUTH.md`. | Named `generate_access_token` in `auth_utils.py` and cited `AUTH.md`. |
| Where can I pay for groceries? | Not tested. | Said it did not know. | Not tested with this exact wording; "Where can I buy groceries?" received the same refusal. |
| Where is the logic for payment processing? | Not tested. | Not tested. | Said it did not know. |
| Which fields are stored in the users table? | Not tested. | Retrieval found no qualifying passage in the sample evaluation. | Not tested; the same retrieval result would cause a refusal before the model is called. |

Naive mode sounded helpful but was not grounded in the docs. Retrieval-only
returned direct evidence, while RAG produced a more concise answer with a
source for the auth question. These examples do not establish that RAG is
always correct.

## 5. Failure Cases and Guardrails

- **Auth token, naive mode:** The answer suggested generic places to search
  rather than the documented function. A grounded answer should identify
  `generate_access_token` in `auth_utils.py`.
- **Users-table fields, retrieval:** The sample evaluation found no passage,
  even though the database guide lists the fields. It should retrieve the
  relevant table; RAG inherits the same failure.

The assistant should refuse when the docs contain no relevant information,
such as the grocery or payment questions, or when retrieved passages do not
provide enough evidence. Retrieval applies matching thresholds and limits the
number of passages; RAG also instructs the model to refuse unsupported answers.
These guardrails are heuristic and can both reject valid answers and allow
irrelevant passages through.

## 6. Limitations and Future Improvements

**Limitations**

1. Naive mode does not include documentation in its prompt.
2. Exact-ish word matching can miss relevant passages with different wording.
3. RAG depends on retrieved evidence and can still misinterpret it or generate
   unsupported claims.
4. The evaluation checks filenames, not answer correctness, and counts
   questions without expected filenames as misses.

**Future improvements**

1. Improve retrieval for synonyms and structured content such as tables.
2. Evaluate answer quality and correct refusals, not just retrieved filenames.
3. Compare the same questions across all modes, including more failure cases.

## 7. Responsible Use

Incorrect or unsupported guidance about authentication, configuration, or
data handling could lead developers to make unsafe changes. Sample documents
may also differ from the actual application being examined.

- Verify answers and citations against the original documentation and code.
- Treat refusals as uncertainty, not proof that information does not exist.
- Do not rely on generated guidance alone for security-sensitive decisions.

## 8. Quiz Me! Responsible-AI Reflection

### Limitations and Potential Bias

After developing and testing this project, my main worry is that Gemini could
generate unsupported or misleading questions or answers. As a Gemini AI
Studio user, I do not control the model. The application's checks validate
the quiz format and source filenames, not whether an answer is actually
supported. A misleading question could pass those checks, or an answer could
be marked wrong because the generated answer key is incorrect. I also have
little control over how many tokens quiz generation will consume.

With limited documentation in `docs/`, I cannot guarantee that all five
questions will cover different material or have clear answer choices. While
the application rejects identical questions, similar questions with different
wording may still pass through. Lexical retrieval can also favor some material
and miss other relevant passages.

### Misuse and Safeguards

My concern is that a user could accept and remember a wrong answer instead of
reviewing the source. The documentation itself may be outdated, and Gemini
could also phrase its contents incorrectly. A source filename helps users
find the document, but it does not prove that the answer is correct.

I would like a future version to show the relevant document section with the
correct answer so users do not have to search for it. I would also like a
retrieval-based check of whether generated answers are supported by the
documents. Neither safeguard is implemented yet, and an automated check
would still need review. Retrieved passages are sent to Gemini, so sensitive
information should not be placed in the documents.

### What Surprised Me

Getting started with AI was easier and less daunting than I expected. It was
quick and intuitive, and there was plenty of documentation to help when I
was confused. At the same time, building the quiz showed me why AI output
still needs to be checked against its sources. I was also impressed by the
quality of the text I received from a Flash Lite model and how quickly it
generated a quiz. I relied on Gemini to phrase the questions and asked it to
base them on the retrieved documentation.

### Collaboration With AI

I worked with AI to clarify my requirements, design diagrams, implement the
terminal quiz, debug, and test the workflow. I accepted the suggestion to adapt
DocuBot's existing lexical retriever instead of adding an embedding model.

During the design phase, I chose to show only the correct answer and source
for missed questions, without generating explanations, to reduce the number
of tokens consumed per quiz.

## 9. Terminal Quiz Me! Responsible-AI Reflection

I collaborated with AI to clarify the requirements, sketch system and
architecture diagrams, and implement and test the terminal workflow. I
accepted the suggestion to adapt DocuBot's existing lexical retriever instead
of adding an embedding model. This reused existing code and avoided extra
processing and dependencies. However, I turned down a suggestion to use Gemini
to create explanations for the questions because I wanted the application to
run quickly and use fewer tokens.

The system can miss relevant material because retrieval relies on word
matching, and Gemini may generate an incorrect or ambiguous question even
when it cites a real file. Validation checks structure and source filenames,
not factual support. The tests mock Gemini, and the recorded live run is only
one example. I should review questions and answers against the cited docs and
avoid putting sensitive content in passages sent to the model.
