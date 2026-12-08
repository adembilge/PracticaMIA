import pytest

from ingest.titles import readable_title


@pytest.mark.parametrize(
    ("title", "url", "expected"),
    [
        ("Passaporto elettronico", "https://x.it/a", "Passaporto elettronico"),
        ("Che cos'è", "https://x.it/a", "Che cos'è · Fonte"),
        (
            "Layout 1",
            "https://x.it/documents/1/Folder_CodiceFiscale.pdf/218dc638-ced1",
            "Folder CodiceFiscale · Fonte",
        ),
        (
            "Ministero della Giustizia",
            "https://x.it/giustizia/page/it/casellario_giudiziale",
            "Casellario giudiziale · Fonte",
        ),
        (
            "NEWS",
            "https://x.it/temi/ammortizzatori-sociali/Pagine/default",
            "Ammortizzatori sociali · Fonte",
        ),
        ("NEWS", "https://x.it/", "Fonte"),
        ("document", "https://x.it/articolo/10301", "Fonte"),
    ],
)
def test_readable_title(title, url, expected):
    assert readable_title(title, "Fonte", url) == expected
