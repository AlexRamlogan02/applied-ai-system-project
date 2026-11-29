import unittest
from io import BytesIO
from unittest.mock import Mock, patch

from pptx import Presentation
from pptx.util import Inches
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from QuizMe.backend.documents import (
    Document,
    DocumentLimitError,
    Page,
    Upload,
    process_uploads,
)
from QuizMe.backend.quiz import (
    GeminiQuizModel,
    InsufficientEvidenceError,
    QuizGenerationError,
    generate_quiz,
)
from QuizMe.backend.retrieval import NotesIndex, chunk_documents
from QuizMe.backend.system import Difficulty


def pptx_bytes():
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    shape = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(4), Inches(1))
    shape.text_frame.text = "Study notes"
    table = slide.shapes.add_table(1, 1, Inches(1), Inches(2), Inches(2), Inches(1)).table
    table.cell(0, 0).text = "Table notes"
    stream = BytesIO()
    presentation.save(stream)
    return stream.getvalue()


def pdf_bytes():
    writer = PdfWriter()
    page = writer.add_blank_page(width=200, height=200)
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})
    })
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 10 100 Td (PDF study notes) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


class FakeEmbeddingModel:
    def encode(self, texts):
        return [[1.0, 0.0] if "apple" in text.lower() else [0.0, 1.0] for text in texts]


def candidate(number, chunk_id=0):
    return {
        "text": f"Question {number}?",
        "correct_index": 0,
        "options": [
            {"text": f"Option {i}", "explanation": f"Explanation {i}", "chunk_ids": [chunk_id]}
            for i in range(4)
        ],
    }


class FakeQuizModel:
    def __init__(self, questions, verdicts=None):
        self.questions = questions
        self.verdicts = verdicts
        self.calls = 0

    def generate(self, prompt, schema):
        self.calls += 1
        if "questions" in schema["properties"]:
            return {"questions": self.questions}
        if self.verdicts is not None:
            return {"verdicts": self.verdicts}
        return {"verdicts": [{"id": i, "supported": True} for i in range(len(self.questions))]}


class DocumentTests(unittest.TestCase):
    def test_extracts_pdf_text_and_content_id(self):
        data = pdf_bytes()
        document = process_uploads([Upload("notes.pdf", data)]).documents[0]
        self.assertIn("PDF study notes", document.pages[0].text)
        self.assertEqual(len(document.content_id), 64)

    def test_extracts_slides_and_reports_failed_upload(self):
        result = process_uploads([
            Upload("notes.pptx", pptx_bytes()),
            Upload("legacy.ppt", b"not supported"),
        ])
        self.assertEqual(len(result.documents), 1)
        self.assertEqual(result.documents[0].pages[0].number, 1)
        self.assertIn("Study notes", result.documents[0].pages[0].text)
        self.assertIn("Table notes", result.documents[0].pages[0].text)
        self.assertEqual(result.failures[0].name, "legacy.ppt")

    def test_file_and_combined_page_limits(self):
        with self.assertRaises(DocumentLimitError):
            process_uploads([])
        with self.assertRaises(DocumentLimitError):
            process_uploads([Upload(str(i), b"") for i in range(3)])
        pages = tuple(Page("a.pdf", i, "text") for i in range(1, 112))
        with patch("QuizMe.backend.documents._extract", return_value=Document("a.pdf", "id", pages)):
            with self.assertRaises(DocumentLimitError):
                process_uploads([Upload("a.pdf", b"data")])
        first = Document("a.pdf", "a", tuple(Page("a.pdf", i, "text") for i in range(1, 61)))
        second = Document("b.pdf", "b", tuple(Page("b.pdf", i, "text") for i in range(1, 52)))
        with patch("QuizMe.backend.documents._extract", side_effect=[first, second]):
            with self.assertRaises(DocumentLimitError):
                process_uploads([Upload("a.pdf", b"a"), Upload("b.pdf", b"b")])


class RetrievalTests(unittest.TestCase):
    def test_chunks_preserve_citations_and_retrieve_similar_text(self):
        documents = [
            Document("a.pdf", "a", (Page("a.pdf", 1, "apple fruit"), Page("a.pdf", 2, "banana fruit")))
        ]
        chunks = chunk_documents(documents)
        index = NotesIndex(chunks, FakeEmbeddingModel())
        self.assertEqual(index.search("apple", 1)[0].citation.page_or_slide, 1)
        self.assertEqual(index.search("banana", 1)[0].citation.page_or_slide, 2)
        with self.assertRaises(ValueError):
            index.search("")

    def test_chunk_overlap_and_invalid_settings(self):
        document = Document("a.pdf", "a", (Page("a.pdf", 1, "one two three four five six"),))
        chunks = chunk_documents([document], size=12, overlap=3)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(chunk.citation.page_or_slide == 1 for chunk in chunks))
        with self.assertRaises(ValueError):
            chunk_documents([document], size=3, overlap=3)


class GenerationTests(unittest.TestCase):
    def setUp(self):
        document = Document("notes.pdf", "a", (Page("notes.pdf", 1, "apple notes"),))
        self.index = NotesIndex(chunk_documents([document]), FakeEmbeddingModel())

    def test_generates_grades_and_reports_progress(self):
        model = FakeQuizModel([candidate(i) for i in range(6)])
        progress = []
        quiz = generate_quiz(self.index, Difficulty.EASY, model, lambda a, b: progress.append((a, b)))
        self.assertEqual(len(quiz.get_questions()), 6)
        self.assertEqual(quiz.score([0] * 6), 6)
        self.assertEqual(quiz.get_questions()[0].options[0].citations[0].document, "notes.pdf")
        self.assertEqual(progress, [(1, 1)])

    def test_rejects_bad_citations_and_unsupported_questions(self):
        questions = [candidate(i) for i in range(5)] + [candidate(5, 999)]
        # Five well-formed candidates, one of which fails the evidence check.
        model = FakeQuizModel(questions, [{"id": i, "supported": i != 0} for i in range(5)])
        with self.assertRaises(InsufficientEvidenceError):
            generate_quiz(self.index, Difficulty.MEDIUM, model)

    def test_missing_verdict_is_an_error_not_an_approval(self):
        model = FakeQuizModel([candidate(i) for i in range(5)], [{"id": 0, "supported": True}])
        with self.assertRaises(QuizGenerationError):
            generate_quiz(self.index, Difficulty.HARD, model)

    def test_duplicate_questions_do_not_satisfy_minimum(self):
        model = FakeQuizModel([candidate(1)] * 5, [{"id": 0, "supported": True}])
        with self.assertRaises(InsufficientEvidenceError):
            generate_quiz(self.index, Difficulty.EASY, model)

    def test_quiz_is_capped_at_twenty_questions(self):
        model = FakeQuizModel([candidate(i) for i in range(25)])
        self.assertEqual(len(generate_quiz(self.index, Difficulty.EASY, model).get_questions()), 20)

    def test_rejects_placeholder_key(self):
        with self.assertRaises(ValueError):
            GeminiQuizModel("your_gemini_api_key_here")

    def test_gemini_client_uses_structured_json(self):
        with patch("QuizMe.backend.quiz.genai.Client") as client_class:
            client_class.return_value.models.generate_content.return_value = Mock(text='{"questions": []}')
            response = GeminiQuizModel("example-key").generate("prompt", {"type": "object"})
            self.assertEqual(response, {"questions": []})
            call = client_class.return_value.models.generate_content.call_args
            self.assertEqual(call.kwargs["model"], "gemini-3.5-flash-lite")
            self.assertEqual(call.kwargs["config"].response_mime_type, "application/json")


if __name__ == "__main__":
    unittest.main()
