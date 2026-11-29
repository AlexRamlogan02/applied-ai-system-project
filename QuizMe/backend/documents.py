from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import List, Sequence, Tuple
from zipfile import BadZipFile

from pypdf import PdfReader
from pypdf.errors import PdfReadError
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.exc import PackageNotFoundError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Upload:
    name: str
    content: bytes


@dataclass(frozen=True)
class Page:
    document: str
    number: int
    text: str


@dataclass(frozen=True)
class Document:
    name: str
    content_id: str
    pages: Tuple[Page, ...]


@dataclass(frozen=True)
class DocumentFailure:
    name: str
    reason: str


@dataclass(frozen=True)
class ProcessingResult:
    documents: Tuple[Document, ...]
    failures: Tuple[DocumentFailure, ...]


class DocumentLimitError(ValueError):
    pass


def _shape_text(shapes) -> List[str]:
    parts = []
    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            parts.extend(_shape_text(shape.shapes))
        elif shape.has_text_frame and shape.text_frame.text.strip():
            parts.append(shape.text_frame.text)
        if shape.has_table:
            for row in shape.table.rows:
                parts.extend(cell.text for cell in row.cells if cell.text.strip())
    return parts


def _extract(upload: Upload) -> Document:
    extension = Path(upload.name).suffix.lower()
    stream = BytesIO(upload.content)
    if extension == ".pdf":
        reader = PdfReader(stream)
        if reader.is_encrypted:
            raise ValueError("Encrypted PDFs are not supported.")
        pages = tuple(
            Page(upload.name, number, page.extract_text() or "")
            for number, page in enumerate(reader.pages, 1)
        )
    elif extension == ".pptx":
        presentation = Presentation(stream)
        pages = tuple(
            Page(
                upload.name,
                number,
                "\n".join(_shape_text(slide.shapes)),
            )
            for number, slide in enumerate(presentation.slides, 1)
        )
    else:
        raise ValueError("Only PDF and PPTX files are supported.")
    if not any(page.text.strip() for page in pages):
        raise ValueError("No selectable text was found in the document.")
    return Document(upload.name, hashlib.sha256(upload.content).hexdigest(), pages)


def process_uploads(uploads: Sequence[Upload]) -> ProcessingResult:
    """Extract successful uploads and report individual failures."""
    if not 1 <= len(uploads) <= 2:
        raise DocumentLimitError("Upload one or two files.")
    documents: List[Document] = []
    failures: List[DocumentFailure] = []
    names = set()
    content_ids = set()
    total_pages = 0
    for upload in uploads:
        if not upload.name.strip() or upload.name in names:
            failures.append(DocumentFailure(upload.name, "File names must be non-empty and distinct."))
            continue
        names.add(upload.name)
        try:
            document = _extract(upload)
        except ValueError as exc:
            logger.warning("Document processing failed: invalid document.")
            failures.append(DocumentFailure(upload.name, str(exc)))
            continue
        except (PdfReadError, PackageNotFoundError, BadZipFile, KeyError, OSError):
            logger.warning("Document processing failed: unreadable document.")
            failures.append(DocumentFailure(upload.name, "The file could not be read."))
            continue
        total_pages += len(document.pages)
        if total_pages > 110:
            raise DocumentLimitError("The combined document limit is 110 pages or slides.")
        if document.content_id in content_ids:
            failures.append(DocumentFailure(upload.name, "This document was uploaded more than once."))
            continue
        content_ids.add(document.content_id)
        documents.append(document)
    return ProcessingResult(tuple(documents), tuple(failures))