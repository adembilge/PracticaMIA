"""Text of a PDF a user attaches to a question. Nothing here is written anywhere."""

import re
from io import BytesIO

import pypdf

MAX_PDF_BYTES = 4 * 1024 * 1024
MAX_PAGES = 30
# One request to the model has to hold this next to the official passages and the answer.
MAX_DOCUMENT_CHARS = 6000

_MASK = "[hidden]"
# tells the model that a missing fact may be further on
CUT_MARK = "\n[NOT READ: the document continues, but the rest was left out.]"
# The answer never needs these, so they leave with neither the search nor the model request.
_IDENTIFIERS = (
    # email address
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]*\w"),
    # IBAN, Italian layout, with or without spaces
    re.compile(r"\bIT\s?\d{2}\s?[A-Z](?:\s?\d){10}(?:\s?[A-Z0-9]){12}\b", re.IGNORECASE),
    # codice fiscale, including the letter substitutions used for duplicates
    re.compile(
        r"\b[A-Z]{6}[0-9LMNPQRSTUV]{2}[ABCDEHLMPRST][0-9LMNPQRSTUV]{2}"
        r"[A-Z][0-9LMNPQRSTUV]{3}[A-Z]\b",
        re.IGNORECASE,
    ),
    # passport or residence permit: one or two letters followed by digits
    re.compile(r"\b[A-Z]{1,2}\d{6,9}\b", re.IGNORECASE),
)
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
_SPACES = re.compile(r"[^\S\n]+")
_BLANK_LINES = re.compile(r"\n\s*\n+")


class DocumentError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def mask_identifiers(text: str) -> str:
    for pattern in _IDENTIFIERS:
        text = pattern.sub(_MASK, text)
    return text


def _tidy(text: str) -> str:
    text = _CONTROL.sub(" ", text)
    text = _SPACES.sub(" ", text)
    return _BLANK_LINES.sub("\n\n", text).strip()


def read_pdf(body: bytes) -> dict:
    """Returns text, pages and truncated."""
    if b"%PDF-" not in body[:1024]:
        raise DocumentError("not_pdf", "Only PDF files can be attached.")
    try:
        reader = pypdf.PdfReader(BytesIO(body))
        total = len(reader.pages)
        parts: list[str] = []
        length = 0
        read = 0
        for page in reader.pages[:MAX_PAGES]:
            part = _tidy(page.extract_text() or "")
            read += 1
            parts.append(part)
            length += len(part)
            if length > MAX_DOCUMENT_CHARS:
                break
    except Exception as error:
        # pypdf raises many types on damaged or password protected files
        raise DocumentError("unreadable", "The PDF could not be read.") from error

    # mask before cutting, so the cut cannot leave half of an identifier behind
    text = mask_identifiers(_tidy("\n\n".join(parts)))
    if not text:
        raise DocumentError("no_text", "The PDF has no text. Scanned pages are not supported.")
    truncated = read < total or len(text) > MAX_DOCUMENT_CHARS
    if truncated:
        text = text[: MAX_DOCUMENT_CHARS - len(CUT_MARK)] + CUT_MARK
    return {"text": text, "pages": total, "truncated": truncated}
