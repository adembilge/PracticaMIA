"""Writes the checked answers as plain HTML with a sitemap: python -m app.pages STATIC_DIR"""

import html
import re
import sys
from pathlib import Path

from app.answers import PAGES_DIR, checked_pages

SITE = "https://practicamia.it"

_TEXT = {
    "en": {
        "sources": "Official sources",
        "checked": "Checked on",
        "ask": "Ask your own question",
        "index": "Answers to common questions",
        "note": (
            "PracticaMIA is not a public office. Written by an AI model from the sources below "
            "and checked by a person. Confirm with the office before you act."
        ),
    },
    "it": {
        "sources": "Fonti ufficiali",
        "checked": "Controllata il",
        "ask": "Fai la tua domanda",
        "index": "Risposte alle domande comuni",
        "note": (
            "PracticaMIA non è un ufficio pubblico. Testo scritto da un modello di IA dalle fonti "
            "qui sotto e controllato da una persona. Verifica con l'ufficio prima di agire."
        ),
    },
}

_CSS = """body{max-width:44rem;margin:0 auto;padding:1.5rem;background:#f4f0e6;color:#1d1b16;
font:1.05rem/1.6 system-ui,sans-serif}a{color:#1f4e8c}table{border-collapse:collapse}
td,th{border:1px solid #b9b2a0;padding:.3rem .6rem;text-align:left;vertical-align:top}
.note{font-size:.9rem;color:#5b564a}
"""

# the same light markdown the app reads (frontend/src/lib/markdown.ts)
_HEADING = re.compile(r"^#{1,6}\s+(.*)$")
_BULLET = re.compile(r"^\s*[-*•]\s+(.*)$")
# at most three digits: "2024. " at the start of a line is a year
_NUMBERED = re.compile(r"^\s*(\d{1,3})[.)]\s+(.*)$")
_RULE = re.compile(r"^\s*(-{3,}|\*{3,})\s*$")
_DIVIDER = re.compile(r"^\s*\|?\s*:?-{3,}")
_STRONG = re.compile(r"\*\*([^*\n]+)\*\*")
_EM = re.compile(r"(?<![\w*])\*([^*\s][^*\n]*)\*(?!\w)")
_BREAK = re.compile(r"<br\s*/?>", re.IGNORECASE)


def _inline(text: str) -> str:
    text = _STRONG.sub(r"<strong>\1</strong>", html.escape(text))
    return _EM.sub(r"<em>\1</em>", text)


def _cells(line: str, tag: str) -> str:
    cells = _BREAK.sub(" ", line).strip().strip("|").split("|")
    return "<tr>" + "".join(f"<{tag}>{_inline(c.strip())}</{tag}>" for c in cells) + "</tr>"


_LEAD_IN = re.compile(r":\s*(\*\*)?\s*$|^\*\*[^*]+\*\*\s*$")


def to_html(markdown: str) -> str:
    """Everything is escaped first: the text comes from a model."""
    out: list[str] = []
    lines = markdown.split("\n")
    open_tag = ""

    def close() -> None:
        nonlocal open_tag
        if open_tag:
            out.append(f"</{open_tag}>")
            open_tag = ""

    def start(tag: str, attributes: str = "") -> None:
        nonlocal open_tag
        if open_tag != tag:
            close()
            out.append(f"<{tag}{attributes}>")
            open_tag = tag

    number = 0
    # the number the next item of an interrupted list would carry
    following_item = 0
    # a line that introduces something, so a "1." after it starts a list of its own
    led_in = False
    while number < len(lines):
        line = lines[number]
        following = lines[number + 1] if number + 1 < len(lines) else ""
        if not line.strip():
            # a blank line inside a list does not restart it
            if open_tag == "p":
                close()
        elif line.lstrip().startswith("```"):
            close()
        elif "|" in line and "|" in following and _DIVIDER.match(following):
            close()
            following_item = 0
            out.append("<table>" + _cells(line, "th"))
            number += 2
            while number < len(lines) and "|" in lines[number]:
                out.append(_cells(lines[number], "td"))
                number += 1
            out.append("</table>")
            continue
        elif _RULE.match(line):
            close()
            following_item = 0
            out.append("<hr>")
        elif heading := _HEADING.match(line):
            close()
            following_item = 0
            out.append(f"<h2>{_inline(heading[1])}</h2>")
        elif bullet := _BULLET.match(line):
            following_item = 0
            start("ul")
            out.append(f"<li>{_inline(bullet[1])}</li>")
        elif numbered := _NUMBERED.match(line):
            if open_tag != "ol":
                first = int(numbered[1])
                if first == 1 and led_in:
                    following_item = 0
                if first < following_item:
                    first = following_item
                following_item = first
                start("ol", f' start="{first}"')
            following_item += 1
            led_in = False
            out.append(f"<li>{_inline(numbered[2])}</li>")
        elif open_tag in ("ul", "ol") and line[0].isspace() and lines[number - 1].strip():
            out[-1] = f"{out[-1].removesuffix('</li>')} {_inline(line.strip())}</li>"
        else:
            quoted = line.lstrip().startswith(">")
            text = line.lstrip().lstrip(">").strip() if quoted else line
            if open_tag == "p":
                out.append("<br>")
            start("p")
            led_in = bool(_LEAD_IN.search(text))
            out.append(_inline(text))
        number += 1
    close()
    return "\n".join(out)


def _document(language: str, title: str, path: str, body: str) -> str:
    return f"""<!doctype html>
<html lang="{language}">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} · PracticaMIA</title>
<link rel="canonical" href="{SITE}{path}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/answers.css">
</head>
<body>
{body}
</body>
</html>
"""


def _page(page: dict) -> str:
    text = _TEXT[page["language"]]
    # several passages can come from one document
    links = {source["url"]: source["title"] for source in page["sources"]}
    sources = "".join(
        f'<li><a href="{html.escape(url)}">{html.escape(title)}</a></li>'
        for url, title in links.items()
    )
    body = f"""<p><a href="/answers">{text["index"]}</a></p>
<main>
<h1>{html.escape(page["question"])}</h1>
{to_html(page["answer"])}
<h2>{text["sources"]}</h2>
<ul>{sources}</ul>
<p class="note">{text["note"]} {text["checked"]} {html.escape(page["checked"])}.</p>
<p><a href="/">{text["ask"]}</a></p>
</main>"""
    return _document(page["language"], page["question"], f"/answers/{page['name']}", body)


def _index(pages: list[dict]) -> str:
    parts = []
    for language, text in _TEXT.items():
        items = "".join(
            f'<li><a href="/answers/{page["name"]}">{html.escape(page["question"])}</a></li>'
            for page in pages
            if page["language"] == language
        )
        if items:
            parts.append(f'<section lang="{language}"><h1>{text["index"]}</h1><ul>{items}</ul></section>')
    return _document("en", _TEXT["en"]["index"], "/answers", "\n".join(parts))


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def build(static: Path, directory: Path = PAGES_DIR) -> int:
    pages = checked_pages(directory)
    paths = ["/"]
    if pages:
        _write(static / "answers.css", _CSS)
        _write(static / "answers" / "index.html", _index(pages))
        paths.append("/answers")
    for page in pages:
        _write(static / "answers" / page["name"] / "index.html", _page(page))
        paths.append(f"/answers/{page['name']}")
    urls = "".join(f"<url><loc>{SITE}{path}</loc></url>\n" for path in paths)
    _write(
        static / "sitemap.xml",
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n',
    )
    _write(static / "robots.txt", f"User-agent: *\nDisallow: /api/\nSitemap: {SITE}/sitemap.xml\n")
    return len(pages)


if __name__ == "__main__":
    print(f"Published answers: {build(Path(sys.argv[1]))}")
