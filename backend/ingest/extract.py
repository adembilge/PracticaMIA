from io import BytesIO

import pypdf
import trafilatura


_MIN_WORDS = 200


def extract_html(body: bytes, url: str) -> tuple[str, str]:
    text = trafilatura.extract(body, url=url, output_format="txt")
    if text is None or len(str(text).split()) < _MIN_WORDS:
        # Law pages (normattiva.it) look like boilerplate to the default mode.
        # Recall mode keeps more; use it only when it yields clearly more text.
        recalled = trafilatura.extract(
            body, url=url, output_format="txt", favor_recall=True
        )
        if recalled is not None and len(str(recalled).split()) > len(
            str(text or "").split()
        ):
            text = recalled
    if text is None or not str(text).strip():
        return ("", "")

    metadata = trafilatura.extract_metadata(body, default_url=url)
    title = ""
    if metadata is not None and metadata.title:
        title = str(metadata.title).strip()

    return (title, str(text).strip())


def extract_pdf(body: bytes) -> tuple[str, str]:
    reader = pypdf.PdfReader(BytesIO(body))
    pages = [page.extract_text() or "" for page in reader.pages]
    text = "\n".join(pages)
    if not text.strip():
        return ("", "")

    title = "document"
    if reader.metadata is not None and reader.metadata.title:
        raw = str(reader.metadata.title).strip()
        if raw:
            title = raw

    return (title, text)