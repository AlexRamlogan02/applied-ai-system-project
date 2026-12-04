# Original Project - DocuBot

DocuBot is a documentation assistant with four modes: an ungrounded Gemini
response, retrieval-only results, retrieval-augmented generation (RAG), and
Quiz Me!. Its lexical retrieval ranks paragraphs by matching query words and
headings, but can miss answers expressed in different words.

## Quiz Me! terminal mode

Run `python main.py` from the repository root and select mode 4. With
`GEMINI_API_KEY` set in the environment or `.env`, DocuBot retrieves passages
across the top-level `.md` and `.txt` files in `docs/` and asks Gemini to
generate five multiple-choice questions. Answer each with A–D; enter `q` to
cancel. After the last answer, the terminal shows the score and the correct
answer and source filename for each missed question.

The quiz stops if passages are unavailable, Gemini reports insufficient
evidence, or the generated quiz fails validation. It does not show a partial
quiz. Validation checks the response format and source filenames, not factual
accuracy; verify answers against the cited documents. Retrieved passages are
sent to Gemini, so do not put sensitive information in the documents.

## Reflection

This project taught me how to plan and draft an AI application, manage API
tokens responsibly, and review its output rather than assuming it is correct.
My responsible-AI reflection is in [model_card.md](model_card.md).
