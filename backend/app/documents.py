"""Text of a PDF a user attaches to a question. Nothing here is written anywhere."""

import multiprocessing
import re
import threading
from io import BytesIO

import pypdf

MAX_PDF_BYTES = 4 * 1024 * 1024
MAX_PAGES = 30
# One request to the model has to hold this next to the official passages and the answer.
MAX_DOCUMENT_CHARS = 6000
# A small compressed file can unpack into minutes of reading.
PDF_SECONDS = 15
_READERS = threading.BoundedSemaphore(2)

_MASK = "[hidden]"
# tells the model that a missing fact may be further on
CUT_MARK = "\n[NOT READ: the document continues, but the rest was left out.]"
# The answer never needs these, so they leave with neither the search nor the model request.
# Tried only where an address can start, and no longer than one can be: a run of dots or pluses
# would otherwise take quadratic time.
_EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]{1,254}@[\w-]{1,63}\.[\w.-]{0,189}\w")
# IBAN, Italian layout, with or without spaces
_ITALIAN_IBAN = re.compile(
    r"\bIT\s?\d{2}\s?[A-Z](?:\s?\d){10}(?:\s?[A-Z0-9]){12}\b", re.IGNORECASE
)
# any other IBAN, in capitals only so that ordinary words are not taken
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]){11,30}\b")
# codice fiscale, including the letter substitutions used for duplicates
_FISCAL_CODE = re.compile(
    r"\b[A-Z]{3} ?[A-Z]{3} ?[0-9LMNPQRSTUV]{2}[ABCDEHLMPRST][0-9LMNPQRSTUV]{2}"
    r" ?[A-Z][0-9LMNPQRSTUV]{3}[A-Z]\b",
    re.IGNORECASE,
)
# electronic identity card
_IDENTITY_CARD = re.compile(r"\b[A-Z]{2}\d{5}[A-Z]{2}\b", re.IGNORECASE)
# passport or residence permit: one or two letters followed by digits. With a space the
# letters must be capitals, so that "a 1234567" stays.
_PASSPORT = re.compile(r"\b[A-Z]{1,2}\d{6,9}\b", re.IGNORECASE)
_SPACED_PASSPORT = re.compile(r"\b[A-Z]{1,2} \d{7,9}\b")
# an office's file number has the same shape and the answer may need it
_PROTOCOL = re.compile(r"prot(?:ocollo)?\.?\s*(?:n\.?|nr\.?)?\s*$", re.IGNORECASE)
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
_SPACES = re.compile(r"[^\S\n]+")
_BLANK_LINES = re.compile(r"\n\s*\n+")


class DocumentError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _hide_iban(match: re.Match) -> str:
    # a heading in capitals has no run of digits
    return _MASK if sum(c.isdigit() for c in match[0]) >= 8 else match[0]


def _hide_passport(match: re.Match) -> str:
    before = match.string[max(0, match.start() - 25) : match.start()]
    return match[0] if _PROTOCOL.search(before) else _MASK


def mask_identifiers(text: str) -> str:
    text = _EMAIL.sub(_MASK, text)
    text = _ITALIAN_IBAN.sub(_MASK, text)
    text = _IBAN.sub(_hide_iban, text)
    text = _FISCAL_CODE.sub(_MASK, text)
    text = _IDENTITY_CARD.sub(_MASK, text)
    text = _PASSPORT.sub(_hide_passport, text)
    return _SPACED_PASSPORT.sub(_hide_passport, text)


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


def _read_in_child(connection) -> None:
    try:
        connection.send(("ok", read_pdf(connection.recv_bytes())))
    except DocumentError as error:
        # the exception itself cannot be sent: its two arguments do not survive pickling
        connection.send(("error", error.code, error.message))


def read_pdf_bounded(body: bytes, seconds: float = PDF_SECONDS) -> dict:
    """read_pdf in a process of its own, which is stopped when it takes too long."""
    if not _READERS.acquire(timeout=seconds):
        raise DocumentError("busy", "Other files are being read. Try again.")
    try:
        context = multiprocessing.get_context("spawn")
        ours, theirs = context.Pipe()
        child = context.Process(target=_read_in_child, args=(theirs,), daemon=True)
        child.start()
        # only the child holds this end now, so its death ends both the send and the wait
        theirs.close()
        try:
            # not an argument of the process: start() hangs if the child dies before taking it all
            ours.send_bytes(body)
            result = ours.recv() if ours.poll(seconds) else None
        except (EOFError, OSError):
            result = None
        finally:
            ours.close()
            if child.is_alive():
                child.kill()
            child.join()
    finally:
        _READERS.release()
    if result is None:
        raise DocumentError("unreadable", "The PDF could not be read.")
    if result[0] == "error":
        raise DocumentError(result[1], result[2])
    return result[1]
