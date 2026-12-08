import io
import os
import time
import zlib

import pytest

from app import documents
from app.documents import DocumentError, read_pdf_bounded


def _heavy_pdf(operators: int) -> bytes:
    """About 1 KB on the wire, with many times that to read."""
    content = b"BT /F1 12 Tf " + b"(a) Tj " * operators + b"ET"
    packed = zlib.compress(content, 9)
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(packed) + packed + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(out.tell())
        out.write(b"%d 0 obj\n" % number + body + b"\nendobj\n")
    start = out.tell()
    out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1))
    for offset in offsets:
        out.write(b"%010d 00000 n \n" % offset)
    out.write(b"trailer\n<< /Size %d /Root 1 0 R >>\n" % (len(objects) + 1))
    out.write(b"startxref\n%d\n%%%%EOF" % start)
    return out.getvalue()


def _never_finishes(connection) -> None:
    connection.recv_bytes()
    time.sleep(60)


def test_a_pdf_that_takes_too_long_is_given_up(monkeypatch):
    monkeypatch.setattr(documents, "_read_in_child", _never_finishes)
    started = time.perf_counter()
    with pytest.raises(DocumentError) as caught:
        read_pdf_bounded(_heavy_pdf(3), seconds=1)

    assert caught.value.code == "unreadable"
    assert time.perf_counter() - started < 4


def test_an_ordinary_pdf_is_read_in_the_other_process():
    result = read_pdf_bounded(_heavy_pdf(3))

    assert "aaa" in result["text"].replace(" ", "")
    assert result["pages"] == 1


def _dies_before_reading(connection) -> None:
    os._exit(1)


def test_a_reader_that_dies_early_does_not_leave_the_request_waiting(monkeypatch):
    monkeypatch.setattr(documents, "_read_in_child", _dies_before_reading)

    with pytest.raises(DocumentError) as caught:
        read_pdf_bounded(b"%PDF-" + b"0" * documents.MAX_PDF_BYTES, seconds=5)

    assert caught.value.code == "unreadable"


def test_a_refusal_keeps_its_code_across_processes():
    with pytest.raises(DocumentError) as caught:
        read_pdf_bounded(b"a photo")

    assert caught.value.code == "not_pdf"


def test_only_a_few_files_are_read_at_once(monkeypatch):
    monkeypatch.setattr(documents, "_READERS", documents.threading.BoundedSemaphore(1))
    documents._READERS.acquire()

    with pytest.raises(DocumentError) as caught:
        read_pdf_bounded(_heavy_pdf(3), seconds=0.1)

    assert caught.value.code == "busy"


@pytest.mark.parametrize("text", ["+" * 60_000, "a." * 30_000])
def test_masking_a_long_run_does_not_stall(text):
    started = time.perf_counter()

    documents.mask_identifiers(text)

    assert time.perf_counter() - started < 1
