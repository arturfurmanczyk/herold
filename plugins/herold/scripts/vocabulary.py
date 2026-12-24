"""The words Herold's files use, in English and in Polish. Every pair means the same.

The script reads both languages in any file and writes in the language of the project (`references/formats.md`).
Inside the code only the English word is used.
"""

LANGUAGES = ("en", "pl")

# field -> pairs (English, Polish)
VALUES: dict[str, tuple[tuple[str, str], ...]] = {
    "kind": (("fact", "fakt"), ("statement", "deklaracja"), ("inference", "wniosek"), ("hypothesis", "hipoteza")),
    "state": (("current", "aktualne"), ("to recheck", "do sprawdzenia"), ("to test", "do testu"),
              ("confirmed", "potwierdzone"), ("refuted", "obalone")),
    "decision": (("build", "robimy"), ("check", "sprawdzamy"), ("drop", "odpuszczamy")),
    "novelty": (("new product", "nowy produkt"), ("new group", "nowa grupa"), ("feature", "funkcja")),
    "stage": (("idea", "pomysł"), ("problem check", "sprawdzanie problemu"),
              ("solution check", "sprawdzanie rozwiązania"), ("first payers", "pierwsi płacący"),
              ("growth", "wzrost")),
    "test_status": (("draft", "szkic"), ("frozen", "zamrożony"), ("finished", "zakończony")),
    "result": (("passed", "zaliczony"), ("failed", "niezaliczony"), ("inconclusive", "nierozstrzygnięty")),
    "outcome": (("met", "osiągnięty"), ("missed", "nieosiągnięty"), ("inconclusive", "nierozstrzygnięty")),
    "valid_until": (("review", "przegląd"),),
    "missing": (("no data", "brak danych"), ("unknown", "nie wiadomo")),
    "owner": (("owner", "właściciel"),),
    # the lines of the frozen part of a test
    "frozen_line": (("Hypothesis", "Hipoteza"), ("Who we ask", "Kogo pytamy"), ("Threshold", "Próg"),
                    ("Deadline", "Termin")),
}


def canonical(field: str, value: str) -> str | None:
    """The English word for a value written in either language, None when the field does not allow it."""
    return next((pair[0] for pair in VALUES[field] if value in pair), None)


def shown(field: str, value: str, language: str) -> str:
    """The English word `value` as it is written in a file in this language."""
    column = LANGUAGES.index(language)
    return next(pair[column] for pair in VALUES[field] if pair[0] == value)
