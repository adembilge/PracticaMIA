import pytest

from app.rag.retrieve import mentions_expired_permit


@pytest.mark.parametrize(
    "text",
    [
        "i nostri permessi sono scaduti",
        "I have an expired residence permit",
        "il mio soggiorno è scaduto",
        "Il mio permesso di soggiorno è scaduto, cosa faccio?",
        "Mi è scaduto il permesso di soggiorno, cosa faccio?",
        "My residence permit has expired.",
        "Come rinnovo il permesso di soggiorno?\nsì, scaduto da 3 mesi",
        "I haven't renewed my expired permit",
        "Il passaporto è valido ma è scaduto il permesso",
        "Il permesso di soggiorno di mio marito, che lavora a Milano da tre anni come cuoco, è scaduto",
        "My residence permit, which I got in 2022 for work as a nurse in Rome, has expired",
    ],
)
def test_an_expired_permit_is_recognised(text):
    assert mentions_expired_permit(text)


@pytest.mark.parametrize(
    "text",
    [
        "My passport expired, is my permit still valid?",
        "Il mio permesso non è ancora scaduto, come lo rinnovo?",
        "My permit has not expired yet, how do I renew it?",
        "My permit hasn’t expired",
        "Il permesso di lavoro per il passaporto scaduto",
        "Il mio permesso di costruire è scaduto",
        "My parking permit expired",
        "My work permit... my driving licence expired",
        "permesso scade tra 10 giorni",
        "il permesso di soggiorno e' scaduta la ricevuta",
        "My permesso di soggiorno is expiring",
        "When does my permit expire?",
        "Ho chiesto il rinnovo ma la ricevuta è scaduta, il permesso?",
    ],
)
def test_other_expiries_are_not(text):
    assert not mentions_expired_permit(text)
