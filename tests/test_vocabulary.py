"""The two languages of Herold's files must stay parallel."""

import re
from pathlib import Path

import pytest

import vocabulary

TEMPLATES = Path(vocabulary.__file__).resolve().parent.parent / "templates"
NAMES = ["buyer", "claims", "decisions", "focus", "handoff", "market", "state", "test"]


def template(language, name):
    return (TEMPLATES / language / f"{name}.md").read_text(encoding="utf-8")


def shape(text):
    """What must be the same in both languages: fields, markers, heading levels, table widths, IDs."""
    found = []
    for line in text.split("\n"):
        if line.startswith("|"):
            found.append(("row", line.count("|")))
        elif line.startswith("#"):
            found.append(("heading", len(line) - len(line.lstrip("#"))))
        elif line.startswith("<!--") or line == "---":
            found.append(line)
        elif field := re.match(r"[a-z_]+(?=:)", line):
            found.append(("field", field.group()))
        elif ":" in line:
            found.append("line")
    return found


def test_every_word_has_one_meaning_in_its_field():
    for field, pairs in vocabulary.VALUES.items():
        for column in (0, 1):
            words = [pair[column] for pair in pairs]
            assert len(set(words)) == len(words), field
        for english, polish in pairs:
            assert vocabulary.canonical(field, english) == vocabulary.canonical(field, polish) == english
            assert vocabulary.shown(field, english, "en") == english
            assert vocabulary.shown(field, english, "pl") == polish
        assert vocabulary.canonical(field, "something else") is None


@pytest.mark.parametrize("name", NAMES)
def test_templates_have_the_same_shape(name):
    assert shape(template("en", name)) == shape(template("pl", name))


def test_both_languages_have_every_template():
    for language in vocabulary.LANGUAGES:
        assert sorted(path.stem for path in (TEMPLATES / language).glob("*.md")) == NAMES
        assert f"language: {language}\n" in template(language, "state")


@pytest.mark.parametrize("name", NAMES)
def test_english_templates_are_english(name):
    text = template("en", name)
    assert not re.search("[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]", text)
    for pairs in vocabulary.VALUES.values():
        for english, polish in pairs:
            assert english == polish or not re.search(rf"\b{re.escape(polish)}\b", text), polish


@pytest.mark.parametrize("language", vocabulary.LANGUAGES)
def test_templates_use_the_words_of_the_vocabulary(language):
    test = template(language, "test")
    for english, _ in vocabulary.VALUES["frozen_line"]:
        assert f"\n{vocabulary.shown('frozen_line', english, language)}: \n" in test
    assert f"status: {vocabulary.shown('test_status', 'draft', language)}\n" in test
    assert f"stage: {vocabulary.shown('stage', 'idea', language)}\n" in template(language, "state")


def test_formats_md_lists_every_pair():
    text = (TEMPLATES.parent / "references" / "formats.md").read_text(encoding="utf-8")
    for pairs in vocabulary.VALUES.values():
        assert f"| {', '.join(f'`{a}`' for a, _ in pairs)} | {', '.join(f'`{b}`' for _, b in pairs)} |" in text
