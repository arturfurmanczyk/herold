import xml.etree.ElementTree as ET
import zipfile

import pytest

import herold

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

HANDOFF = """---
format: 1
id: HND-001
decision: DEC-001
measure: czas: 5 min <&>
check_on: 2027-02-01
outcome:
---

# Przekazanie

## Problem

Analitycy gubią pytania
w trakcie wywiadu.

### Szczegóły

<!-- komentarz dla agenta -->
- „Zawsze coś mi umyka” — R1
* drugi punkt,
  który ma dalszy ciąg
1. numerowany

> „Cytat w bloku” — R2

| Kto | Koszt |
|---|---|
| R1 | 2 h \\| tydzień |

**Ważne**: a < b & c > d \x07\x0b koniec
"""


def make(tmp_path, text=HANDOFF, name="a.md"):
    path = tmp_path / "product" / "handoff" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def paragraphs(docx):
    with zipfile.ZipFile(docx) as z:
        for name in z.namelist():
            ET.fromstring(z.read(name))
        root = ET.fromstring(z.read("word/document.xml"))
    out = []
    for p in root.iter(f"{W}p"):
        style = p.find(f"{W}pPr/{W}pStyle")
        text = "".join(t.text or "" for t in p.iter(f"{W}t"))
        out.append((None if style is None else style.get(f"{W}val"), text))
    return out


def test_handoff_writes_docx_with_the_same_content(tmp_path):
    path = make(tmp_path)
    assert herold.main(["handoff", str(path), "--root", str(tmp_path)]) == 0
    assert paragraphs(path.with_suffix(".docx")) == [
        (None, "Decyzja: DEC-001"),
        (None, "Miernik: czas: 5 min <&>"),
        (None, "Data sprawdzenia: 2027-02-01"),
        ("Heading1", "Przekazanie"),
        ("Heading2", "Problem"),
        (None, "Analitycy gubią pytania w trakcie wywiadu."),
        ("Heading3", "Szczegóły"),
        (None, "- „Zawsze coś mi umyka” — R1"),
        (None, "- drugi punkt, który ma dalszy ciąg"),
        (None, "1. numerowany"),
        (None, "„Cytat w bloku” — R2"),
        (None, "Kto | Koszt"),
        (None, "R1 | 2 h | tydzień"),
        (None, "Ważne: a < b & c > d  koniec"),
    ]


def test_handoff_styles_define_the_headings(tmp_path):
    path = make(tmp_path)
    herold.main(["handoff", str(path), "--root", str(tmp_path)])
    with zipfile.ZipFile(path.with_suffix(".docx")) as z:
        names = set(z.namelist())
        styles = ET.fromstring(z.read("word/styles.xml"))
    assert {"[Content_Types].xml", "_rels/.rels", "word/_rels/document.xml.rels"} <= names
    ids = {s.get(f"{W}styleId") for s in styles.iter(f"{W}style")}
    assert {"Heading1", "Heading2", "Heading3"} <= ids


def test_handoff_reads_bom_and_crlf(tmp_path):
    path = make(tmp_path)
    path.write_bytes(b"\xef\xbb\xbf" + HANDOFF.replace("\n", "\r\n").encode("utf-8"))
    assert herold.main(["handoff", str(path), "--root", str(tmp_path)]) == 0
    assert paragraphs(path.with_suffix(".docx"))[0] == (None, "Decyzja: DEC-001")


def test_handoff_takes_path_relative_to_root_and_fills_empty_fields(tmp_path):
    path = make(tmp_path, "---\nformat: 1\nid: HND-001\ndecision: \nmeasure: \ncheck_on: \n---\n# Przekazanie\n")
    assert herold.main(["handoff", "product/handoff/a.md", "--root", str(tmp_path)]) == 0
    assert paragraphs(path.with_suffix(".docx"))[:2] == [
        (None, "Decyzja: brak danych"), (None, "Miernik: brak danych")]


def test_handoff_never_overwrites(tmp_path):
    path = make(tmp_path)
    path.with_suffix(".docx").write_bytes(b"moje")
    assert herold.main(["handoff", str(path), "--root", str(tmp_path)]) == 1
    assert path.with_suffix(".docx").read_bytes() == b"moje"


@pytest.mark.parametrize("text", ["# bez nagłówka\n", "---\nformat: 1\nid: TST-001\n---\n"])
def test_handoff_refuses_a_file_that_is_not_a_handoff(tmp_path, text):
    path = make(tmp_path, text)
    assert herold.main(["handoff", str(path), "--root", str(tmp_path)]) == 1
    assert not path.with_suffix(".docx").exists()


def test_handoff_missing_file_exits_2(tmp_path):
    assert herold.main(["handoff", "nie-ma.md", "--root", str(tmp_path)]) == 2


def test_handoff_in_an_english_project_has_english_labels(tmp_path):
    (tmp_path / "product").mkdir()
    (tmp_path / "product" / "state.md").write_text("---\nformat: 1\nlanguage: en\n---\n", encoding="utf-8")
    path = make(tmp_path, "---\nformat: 1\nid: HND-001\ndecision: DEC-001\nmeasure: brak danych\ncheck_on: \n---\n# H\n")
    assert herold.main(["handoff", str(path), "--root", str(tmp_path)]) == 0
    assert paragraphs(path.with_suffix(".docx"))[:3] == [
        (None, "Decision: DEC-001"), (None, "Measure: no data"), (None, "Check date: no data")]
