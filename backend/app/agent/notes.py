"""What the server adds under an answer. History reading has to recognise these again."""

# also said by the server: the model passes over this rule even when it is given the passage
EXPIRED_TOO_LONG = {
    "en": (
        "Important: article 13 of the immigration law (D.lgs. 286/1998) provides for expulsion "
        "when a residence permit expired more than sixty days ago and its renewal was not "
        "requested. If you have not requested it yet, do not wait."
    ),
    "it": (
        "Importante: l'art. 13 del Testo unico immigrazione (D.lgs. 286/1998) prevede "
        "l'espulsione quando il permesso di soggiorno è scaduto da più di sessanta giorni e non "
        "ne è stato chiesto il rinnovo. Se non l'hai ancora chiesto, non aspettare."
    ),
}
# said by the server, since the model does not reliably say it
PARTLY_READ = {
    "en": "Only the first part of your document was read. Check the rest of it yourself.",
    "it": "È stata letta solo la prima parte del documento. Controlla tu il resto.",
}
CUT_SHORT = {
    "en": "This answer was cut short. Ask for the rest in a new question.",
    "it": "Questa risposta è stata interrotta. Chiedi il resto con una nuova domanda.",
}
SERVER_NOTES = tuple(
    text for note in (EXPIRED_TOO_LONG, PARTLY_READ, CUT_SHORT) for text in note.values()
)
