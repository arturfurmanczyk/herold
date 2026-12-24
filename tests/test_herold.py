import hashlib
import json
import os
import re
import string
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

import herold
import vocabulary

TEMPLATES = Path(herold.__file__).resolve().parent.parent / "templates" / "pl"
TODAY = "2026-12-23"


def write(root, name, text):
    path = root / "product" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    return path


def claims(*rows):
    head = (
        "---\nformat: 1\n---\n\n# Rejestr\n\n<!-- herold:claims -->\n"
        "| ID | Twierdzenie | Rodzaj | Źródło | Sprawdzono | Ważne do | Dowód | Stan |\n"
        "|---|---|---|---|---|---|---|---|\n"
    )
    return head + "".join(row + "\n" for row in rows)


def claim(cid="CLM-001", kind="fakt", source="example.com/p", checked="2026-12-01",
          valid="2027-03-01", level="-", state="aktualne", text="Coś"):
    return f"| {cid} | {text} | {kind} | {source} | {checked} | {valid} | {level} | {state} |"


def hypothesis(cid="CLM-001", level="1", state="do testu"):
    return claim(cid, "hipoteza", "-", "-", "-", level, state)


def decisions(*rows):
    head = (
        "---\nformat: 1\n---\n\n<!-- herold:decisions -->\n"
        "| ID | Data | Decyzja | Czego dotyczy | Nowość | Dowody | Mimo braku dowodu, bo | Kto zdecydował |\n"
        "|---|---|---|---|---|---|---|---|\n"
    )
    return head + "".join(row + "\n" for row in rows)


def decision(did="DEC-001", what="robimy", novelty="funkcja", evidence="CLM-001", reason="-", who="właściciel"):
    return f"| {did} | 2026-12-01 | {what} | Rzecz | {novelty} | {evidence} | {reason} | {who} |"


def frozen_part(hyp="CLM-001", who="analitycy", threshold="3 z 8", due="2027-01-31"):
    return f"\nHipoteza: {hyp}\nKogo pytamy: {who}\nPróg: {threshold}\nTermin: {due}\n"


def make_test(tid="TST-001", status="szkic", result="", frozen="", print_="", part=None, tail="# Wyniki\n"):
    part = frozen_part() if part is None else part
    return (
        f"---\nformat: 1\nid: {tid}\nstatus: {status}\nprevious: \nfrozen: {frozen}\n"
        f"fingerprint: {print_}\nresult: {result}\n---\n\n# Test\n\n"
        f"<!-- herold:frozen:start -->{part}<!-- herold:frozen:end -->\n\n{tail}"
    )


def frozen_test(status="zamrożony", result="", part=None, **kw):
    part = frozen_part() if part is None else part
    return make_test(status=status, result=result, frozen="2026-12-01",
                     print_=herold.fingerprint(part), part=part, **kw)


def handoff(hid="HND-001", check_on="2027-02-01", outcome="", decision_="DEC-001", measure="3 firmy"):
    return (
        f"---\nformat: 1\nid: {hid}\ndecision: {decision_}\nmeasure: {measure}\n"
        f"check_on: {check_on}\noutcome: {outcome}\n---\n\n# Przekazanie\n"
    )


def state(reviewed="2026-12-01", stage="pomysł"):
    return f"---\nformat: 1\nproduct: X\nstage: {stage}\nreviewed: {reviewed}\nnext_step: y\n---\n"


def run_check(root, capsys, today=TODAY):
    capsys.readouterr()
    code = herold.main(["check", "--root", str(root), "--today", today])
    rows = [herold.split_row(line) for line in capsys.readouterr().out.splitlines() if line.startswith("|")]
    assert rows[0] == ["check", "status", "message", "location"]
    return code, rows[2:]


# A1 parsing

def test_frontmatter_bom_and_crlf():
    meta, body = herold.parse_frontmatter("\ufeff---\r\nformat: 1\r\nid: TST-001\r\n---\r\n\r\nTreść\r\n")
    assert meta == {"format": "1", "id": "TST-001"}
    assert body.strip() == "Treść"


def test_frontmatter_value_with_colon_kept_whole():
    meta, _ = herold.parse_frontmatter("---\nmeasure: czas: 5 min\nsource: https://x.pl/a\n---\n")
    assert meta == {"measure": "czas: 5 min", "source": "https://x.pl/a"}


def test_frontmatter_missing():
    assert herold.parse_frontmatter("# Tytuł\n") == ({}, "# Tytuł\n")


def test_table_escaped_pipe_and_link_stay_in_one_cell():
    text = claims(claim(text=r"A \| B [link](https://x.pl/a)"))
    rows = herold.read_table(text, "<!-- herold:claims -->")
    assert rows[0][1] == "A | B [link](https://x.pl/a)"
    assert len(rows[0]) == 8


def test_table_template_row_ignored():
    text = claims(claim("CLM-NNN"), claim("CLM-002"))
    assert [r[0] for r in herold.read_table(text, "<!-- herold:claims -->")] == ["CLM-002"]


def test_table_missing_marker_is_empty():
    assert herold.read_table("| a | b |\n|---|---|\n| 1 | 2 |\n", "<!-- herold:claims -->") == []


def test_table_crlf_bom_and_blank_line_between_rows():
    text = "\ufeff" + claims(claim("CLM-001"), "", claim("CLM-002")).replace("\n", "\r\n")
    assert [r[0] for r in herold.read_table(text, "<!-- herold:claims -->")] == ["CLM-001", "CLM-002"]


def test_table_next_table_is_not_read():
    text = claims(claim("CLM-001"), "", "| Inna | Tabela |", "|---|---|", "| a | b |")
    assert [r[0] for r in herold.read_table(text, "<!-- herold:claims -->")] == ["CLM-001"]


def test_fingerprint_ignores_line_ends_bom_and_trailing_spaces():
    assert herold.fingerprint("a\nb\n") == herold.fingerprint("\ufeffa  \r\nb\t\r\n")
    assert herold.fingerprint("a\nb\n") != herold.fingerprint("a\nc\n")
    assert len(herold.fingerprint("a")) == 64


# A2 new

@pytest.mark.parametrize("kind", ["state", "claims", "market", "focus", "buyer", "decisions"])
def test_new_equals_template_except_date(tmp_path, kind):
    assert herold.main(["new", kind, "--language", "pl", "--root", str(tmp_path)]) == 0
    made = (tmp_path / "product" / f"{kind}.md").read_text(encoding="utf-8")
    template = (TEMPLATES / f"{kind}.md").read_text(encoding="utf-8")
    assert made == template.replace("updated: \n", f"updated: {date.today().isoformat()}\n")


def test_new_twice_exits_1_and_keeps_file(tmp_path):
    herold.main(["new", "claims", "--root", str(tmp_path)])
    path = tmp_path / "product" / "claims.md"
    path.write_text("moje\n", encoding="utf-8")
    assert herold.main(["new", "claims", "--root", str(tmp_path)]) == 1
    assert path.read_text(encoding="utf-8") == "moje\n"


@pytest.mark.parametrize("kind,folder,prefix", [("test", "tests", "TST"), ("handoff", "handoff", "HND")])
def test_new_named_files_get_date_and_next_id(tmp_path, kind, folder, prefix):
    for name in ("a", "b"):
        assert herold.main(["new", kind, "--name", name, "--language", "pl", "--root", str(tmp_path)]) == 0
    today = date.today().isoformat()
    template = (TEMPLATES / f"{kind}.md").read_text(encoding="utf-8")
    for name, number in (("a", "001"), ("b", "002")):
        made = (tmp_path / "product" / folder / f"{today}-{name}.md").read_text(encoding="utf-8")
        assert made == template.replace(f"{prefix}-NNN", f"{prefix}-{number}", 1)


def test_new_same_name_same_day_exits_1(tmp_path):
    herold.main(["new", "test", "--name", "a", "--root", str(tmp_path)])
    assert herold.main(["new", "test", "--name", "a", "--root", str(tmp_path)]) == 1


def test_new_never_reuses_a_cited_id(tmp_path):
    write(tmp_path, "decisions.md", decisions(decision(evidence="TST-004")))
    herold.main(["new", "test", "--name", "a", "--root", str(tmp_path)])
    made = next((tmp_path / "product" / "tests").glob("*.md")).read_text(encoding="utf-8")
    assert "id: TST-005" in made


@pytest.mark.parametrize("slug", ["..", "a/b", "a\\b", "Ą", "a b", "A", "", "a.md"])
def test_new_bad_slug_exits_2(tmp_path, slug):
    assert herold.main(["new", "test", "--name", slug, "--root", str(tmp_path)]) == 2
    assert not (tmp_path / "product").exists()


@pytest.mark.parametrize("argv", [["new", "test"], ["new", "claims", "--name", "a"], ["new", "nope"], ["nope"], []])
def test_wrong_usage_exits_2(tmp_path, argv):
    assert herold.main(argv + ["--root", str(tmp_path)] if argv else argv) == 2


def test_missing_root_exits_2(tmp_path):
    assert herold.main(["new", "claims", "--root", str(tmp_path / "brak")]) == 2
    assert not (tmp_path / "brak").exists()


def test_first_new_creates_private_gitignore_and_keeps_an_existing_one(tmp_path):
    herold.main(["new", "claims", "--root", str(tmp_path)])
    ignore = tmp_path / "product" / "private" / ".gitignore"
    assert ignore.read_text(encoding="utf-8").strip() == "*"
    ignore.write_text("*\n!x\n", encoding="utf-8")
    herold.main(["new", "state", "--root", str(tmp_path)])
    assert ignore.read_text(encoding="utf-8") == "*\n!x\n"


# A3 freeze

def freeze(root, path):
    return herold.main(["freeze", str(path), "--root", str(root)])


def test_freeze_writes_status_date_and_fingerprint(tmp_path):
    write(tmp_path, "state.md", state())  # a Polish project from before the field `language`
    path = write(tmp_path, "tests/2026-12-01-a.md", make_test())
    assert freeze(tmp_path, path) == 0
    meta, _ = herold.parse_frontmatter(path.read_text(encoding="utf-8"))
    assert meta["status"] == "zamrożony"
    assert meta["frozen"] == date.today().isoformat()
    assert meta["fingerprint"] == herold.fingerprint(frozen_part())


def test_freeze_takes_path_relative_to_root_and_keeps_bom_and_crlf(tmp_path):
    path = write(tmp_path, "tests/a.md", "\ufeff" + make_test().replace("\n", "\r\n"))
    assert freeze(tmp_path, "product/tests/a.md") == 0
    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf---\r\n")
    assert raw.count(b"\n") == raw.count(b"\r\n")
    assert herold.parse_frontmatter(raw.decode("utf-8"))[0]["fingerprint"] == herold.fingerprint(frozen_part())


@pytest.mark.parametrize("part", [
    frozen_part(hyp=""), frozen_part(who=""), frozen_part(threshold=""), frozen_part(due=""),
    frozen_part(hyp="-"), frozen_part(threshold="brak danych"), frozen_part(hyp="analitycy zapłacą"),
    frozen_part(due="31.01.2027"), frozen_part(due="2027-02-30"),
])
def test_freeze_refuses_incomplete_threshold(tmp_path, part):
    text = make_test(part=part)
    path = write(tmp_path, "tests/a.md", text)
    assert freeze(tmp_path, path) == 1
    assert path.read_text(encoding="utf-8") == text


def test_freeze_refuses_file_without_frozen_markers(tmp_path):
    path = write(tmp_path, "tests/a.md", make_test().replace("<!-- herold:frozen:end -->", ""))
    assert freeze(tmp_path, path) == 1


def test_freeze_refuses_when_already_frozen(tmp_path):
    path = write(tmp_path, "tests/a.md", make_test())
    freeze(tmp_path, path)
    first = path.read_bytes()
    assert freeze(tmp_path, path) == 1
    assert path.read_bytes() == first


def test_freeze_missing_file_exits_2(tmp_path):
    assert freeze(tmp_path, "product/tests/nie-ma.md") == 2


def test_text_outside_frozen_part_may_change(tmp_path, capsys):
    path = write(tmp_path, "tests/a.md", make_test())
    write(tmp_path, "claims.md", claims(hypothesis()))
    freeze(tmp_path, path)
    path.write_text(path.read_text(encoding="utf-8") + "| R1 | 2026-12-20 | opisał | 2 |\n", encoding="utf-8")
    code, rows = run_check(tmp_path, capsys)
    assert code == 0
    assert [r[1] for r in rows] == ["ok"]


def test_crlf_resave_does_not_change_fingerprint(tmp_path, capsys):
    path = write(tmp_path, "tests/a.md", make_test())
    write(tmp_path, "claims.md", claims(hypothesis()))
    freeze(tmp_path, path)
    path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes().replace(b"\n", b"\r\n"))
    assert run_check(tmp_path, capsys)[1][0][1] == "ok"


# A4 check: every row of the table, with a failing and a passing case

H = {"claims.md": claims(hypothesis())}

CASES = [
    ("herold.format", "error",
     {"claims.md": claims(claim()).replace("format: 1", "format: 2")},
     {"claims.md": claims(claim())}),
    ("herold.format", "error",
     {"claims.md": claims("| CLM-001 | za mało | fakt |")},
     {"claims.md": claims(claim(text=r"a \| b"))}),
    ("herold.format", "error",
     {"claims.md": "---\nformat: 1\n---\n# Bez tabeli\n"},
     {"claims.md": claims()}),
    ("herold.value", "error",
     {"claims.md": claims(claim(kind="pewnik"))},
     {"claims.md": claims(claim(kind="deklaracja"))}),
    ("herold.value", "error",
     {"claims.md": claims(claim(state="chyba"))},
     {"claims.md": claims(claim(state="potwierdzone"))}),
    ("herold.value", "error",
     {"claims.md": claims(hypothesis(level="5"))},
     {"claims.md": claims(hypothesis(level="0"))}),
    ("herold.value", "error",
     {"claims.md": claims(claim(level="3"))},
     {"claims.md": claims(claim(level=""))}),
    ("herold.value", "error",
     {**H, "decisions.md": decisions(decision(what="może"))},
     {**H, "decisions.md": decisions(decision(what="odpuszczamy"))}),
    ("herold.value", "error",
     {**H, "decisions.md": decisions(decision(what="sprawdzamy", novelty="nowość"))},
     {**H, "decisions.md": decisions(decision(what="sprawdzamy", novelty="nowa grupa"))}),
    ("herold.value", "error",
     {"state.md": state(stage="koniec")},
     {"state.md": state(stage="wzrost")}),
    ("herold.value", "error",
     {**H, "tests/a.md": make_test(status="gotowy")},
     {**H, "tests/a.md": make_test(status="szkic")}),
    ("herold.value", "error",
     {**H, "tests/a.md": frozen_test(status="zakończony", result="super")},
     {**H, "tests/a.md": frozen_test(status="zakończony", result="nierozstrzygnięty")}),
    ("herold.id", "error",
     {"claims.md": claims(claim(), claim())},
     {"claims.md": claims(claim(), claim("CLM-002"))}),
    ("herold.id", "error",
     {**H, "tests/a.md": make_test(), "tests/b.md": make_test()},
     {**H, "tests/a.md": make_test(), "tests/b.md": make_test("TST-002")}),
    ("herold.id", "error",
     {**H, "market.md": "---\nformat: 1\nupdated: 2026-12-01\n---\n| X | CLM-009 |\n"},
     {**H, "market.md": "---\nformat: 1\nupdated: 2026-12-01\n---\n| X | CLM-001 |\n"}),
    ("herold.id", "error",
     {**H, "decisions.md": decisions(decision(what="sprawdzamy", evidence="CLM-001, TST-001"))},
     {**H, "decisions.md": decisions(decision(what="sprawdzamy", evidence="CLM-001, TST-001")),
      "tests/a.md": make_test()}),
    ("herold.claim-source", "error",
     {"claims.md": claims(claim(source="-"))},
     {"claims.md": claims(claim(source="docs/a.md"))}),
    ("herold.claim-source", "error",
     {"claims.md": claims(claim(kind="deklaracja", source=""))},
     {"claims.md": claims(claim(kind="deklaracja"))}),
    ("herold.claim-source", "error",
     {"claims.md": claims(claim("CLM-002", "wniosek", "moje przemyślenia", "-", "-"))},
     {"claims.md": claims(claim(), claim("CLM-002", "wniosek", "CLM-001", "-", "-"))}),
    ("herold.claim-date", "error",
     {"claims.md": claims(claim(checked="-"))},
     {"claims.md": claims(claim(checked="2026-12-01"))}),
    ("herold.claim-date", "error",
     {"claims.md": claims(claim(kind="deklaracja", valid="kiedyś"))},
     {"claims.md": claims(claim(kind="deklaracja", valid="przegląd"))}),
    ("herold.claim-expired", "warning",
     {"claims.md": claims(claim(valid="2026-12-22"))},
     {"claims.md": claims(claim(valid=TODAY))}),
    ("herold.claim-expired", "warning",
     {"claims.md": claims(claim(checked="2026-11-30", valid="przegląd")), "state.md": state("2026-12-01")},
     {"claims.md": claims(claim(checked="2026-12-01", valid="przegląd")), "state.md": state("2026-12-01")}),
    ("herold.inference-stale", "warning",
     {"claims.md": claims(claim(valid="2026-12-01"), claim("CLM-002", "wniosek", "CLM-001", "-", "-"))},
     {"claims.md": claims(claim(), claim("CLM-002", "wniosek", "CLM-001", "-", "-"))}),
    ("herold.inference-stale", "warning",
     {"claims.md": claims(claim(state="obalone"), claim("CLM-002", "wniosek", "CLM-001", "-", "-"))},
     {"claims.md": claims(claim(state="potwierdzone"), claim("CLM-002", "wniosek", "CLM-001", "-", "-"))}),
    ("herold.inference-stale", "warning",
     {"claims.md": claims(claim(state="do sprawdzenia"), claim("CLM-002", "wniosek", "CLM-001", "-", "-"))},
     {"claims.md": claims(claim(), claim("CLM-002", "wniosek", "CLM-001", "-", "-"))}),
    ("herold.threshold-changed", "error",
     {**H, "tests/a.md": frozen_test().replace("3 z 8", "1 z 8")},
     {**H, "tests/a.md": frozen_test()}),
    ("herold.threshold-changed", "error",
     {**H, "tests/a.md": make_test(status="zamrożony")},
     {**H, "tests/a.md": make_test(status="szkic")}),
    ("herold.test-overdue", "warning",
     {**H, "tests/a.md": frozen_test(part=frozen_part(due="2026-12-22"))},
     {**H, "tests/a.md": frozen_test(part=frozen_part(due=TODAY))}),
    ("herold.test-result", "error",
     {**H, "tests/a.md": frozen_test(status="zakończony", result="")},
     {**H, "tests/a.md": frozen_test(status="zakończony", result="zaliczony")}),
    ("herold.test-result", "error",
     {**H, "tests/a.md": make_test(status="zakończony", result="zaliczony")},
     {**H, "tests/a.md": frozen_test(status="zakończony", result="niezaliczony")}),
    ("herold.decision-evidence", "error",
     {"claims.md": claims(hypothesis(level="1")), "decisions.md": decisions(decision())},
     {"claims.md": claims(hypothesis(level="2")), "decisions.md": decisions(decision())}),
    ("herold.decision-evidence", "error",
     {"claims.md": claims(hypothesis(level="2")), "decisions.md": decisions(decision(novelty="nowy produkt"))},
     {"claims.md": claims(hypothesis(level="3")), "decisions.md": decisions(decision(novelty="nowy produkt"))}),
    ("herold.decision-evidence", "error",
     {"claims.md": claims(hypothesis(level="4", state="obalone")), "decisions.md": decisions(decision())},
     {"claims.md": claims(hypothesis(level="4", state="potwierdzone")), "decisions.md": decisions(decision())}),
    ("herold.decision-evidence", "error",
     {"claims.md": claims(claim()), "decisions.md": decisions(decision(novelty="nowa grupa"))},
     {"claims.md": claims(claim()),
      "decisions.md": decisions(decision(novelty="nowa grupa", reason="chcę zdążyć"))}),
    ("herold.decision-owner", "error",
     {**H, "decisions.md": decisions(decision(what="sprawdzamy", who="-"))},
     {**H, "decisions.md": decisions(decision(what="sprawdzamy"))}),
    ("herold.outcome-due", "warning",
     {**H, "decisions.md": decisions(decision(what="sprawdzamy")),
      "handoff/a.md": handoff(check_on="2026-12-22")},
     {**H, "decisions.md": decisions(decision(what="sprawdzamy")),
      "handoff/a.md": handoff(check_on="2026-12-22", outcome="osiągnięty, 3 firmy, 2026-12-21, właściciel")}),
    ("herold.outcome-unmeasurable", "warning",
     {**H, "decisions.md": decisions(decision(what="sprawdzamy")), "handoff/a.md": handoff(measure="brak danych")},
     {**H, "decisions.md": decisions(decision(what="sprawdzamy")), "handoff/a.md": handoff()}),
    ("herold.outcome-verdict", "warning",
     {**H, "decisions.md": decisions(decision(what="sprawdzamy")), "handoff/a.md": handoff(outcome="poszło dobrze")},
     {**H, "decisions.md": decisions(decision(what="sprawdzamy")),
      "handoff/a.md": handoff(outcome="nieosiągnięty: 1 firma, 2026-12-21, właściciel")}),
]


def ids(cases):
    return [f"{i}-{c[0]}" for i, c in enumerate(cases)]


@pytest.mark.parametrize("check,status,bad,good", CASES, ids=ids(CASES))
def test_check_reports_the_problem(tmp_path, capsys, check, status, bad, good):
    for name, text in bad.items():
        write(tmp_path, name, text)
    code, rows = run_check(tmp_path, capsys)
    # An expired source is itself reported next to the inference that rests on it.
    if check == "herold.inference-stale":
        rows = [r for r in rows if r[0] != "herold.claim-expired"]
    assert [(r[0], r[1]) for r in rows] == [(check, status)], rows
    assert rows[0][2] and rows[0][3].startswith("product/")
    assert code == (1 if status == "error" else 0)


@pytest.mark.parametrize("check,status,bad,good", CASES, ids=ids(CASES))
def test_check_passes_the_twin(tmp_path, capsys, check, status, bad, good):
    for name, text in good.items():
        write(tmp_path, name, text)
    code, rows = run_check(tmp_path, capsys)
    assert [r[1] for r in rows] == ["ok"], rows
    assert code == 0


def test_check_without_product_folder_warns_and_names_review(tmp_path, capsys):
    code, rows = run_check(tmp_path, capsys)
    assert code == 0
    assert len(rows) == 1 and rows[0][1] == "warning" and "/herold:review" in rows[0][2]


def test_check_half_present_explains_the_missing_file(tmp_path, capsys):
    write(tmp_path, "decisions.md", decisions(decision(what="sprawdzamy")))
    code, rows = run_check(tmp_path, capsys)
    assert code == 1
    assert rows[0][0] == "herold.id" and "claims.md" in rows[0][2]


def test_check_ok_row_names_files_not_created_yet(tmp_path, capsys):
    write(tmp_path, "claims.md", claims(claim()))
    _, rows = run_check(tmp_path, capsys)
    assert "state.md" in rows[0][2]


def test_check_fresh_files_from_new_are_clean(tmp_path, capsys):
    for kind in ("state", "claims", "market", "focus", "buyer", "decisions"):
        herold.main(["new", kind, "--root", str(tmp_path)])
    herold.main(["new", "test", "--name", "a", "--root", str(tmp_path)])
    herold.main(["new", "handoff", "--name", "a", "--root", str(tmp_path)])
    code, rows = run_check(tmp_path, capsys, today=date.today().isoformat())
    assert code == 0 and [r[1] for r in rows] == ["ok"], rows


def test_check_ignores_private_notes(tmp_path, capsys):
    write(tmp_path, "private/notes.md", "Rozmowa o CLM-999, bez nagłówka")
    write(tmp_path, "claims.md", claims(claim()))
    assert run_check(tmp_path, capsys)[1][0][1] == "ok"


def test_check_unreadable_encoding_is_an_error_not_a_crash(tmp_path, capsys):
    path = tmp_path / "product" / "state.md"
    path.parent.mkdir()
    path.write_bytes("---\nformat: 1\nproduct: żółć\n---\n".encode("cp1250"))
    code, rows = run_check(tmp_path, capsys)
    assert code == 1 and rows[0][0] == "herold.format"


def test_check_pipe_in_a_value_does_not_shift_the_report(tmp_path, capsys):
    write(tmp_path, "claims.md", claims(claim(kind=r"a\|b")))
    _, rows = run_check(tmp_path, capsys)
    assert all(len(r) == 4 for r in rows)


def test_check_bad_today_exits_2(tmp_path):
    assert herold.main(["check", "--root", str(tmp_path), "--today", "jutro"]) == 2


# A5 inventory

def touch(root, name, text="x"):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def inventory(root, capsys):
    capsys.readouterr()
    assert herold.main(["inventory", "--root", str(root)]) == 0
    return capsys.readouterr().out


def test_inventory_lists_folders_count_and_newest_without_content(tmp_path, capsys):
    touch(tmp_path, "Cowork/branding/a.md", "TAJNA TREŚĆ")
    newer = touch(tmp_path, "Cowork/branding/b.DOCX")
    touch(tmp_path, "Cowork/branding/c.png")
    os.utime(tmp_path / "Cowork/branding/a.md", (0, 0))
    os.utime(newer, (1_700_000_000, 1_700_000_000))
    touch(tmp_path, "README.md")
    touch(tmp_path, "src/code.py")
    out = inventory(tmp_path, capsys)
    assert f"| Cowork/branding | 2 | {date.fromtimestamp(1_700_000_000)} |" in out
    assert "| . | 1 |" in out
    assert "| src" not in out
    assert "TAJNA" not in out


def test_product_files_skip_trial_kits_and_hidden_folders(tmp_path):
    product = tmp_path / "product"
    for name in ("state.md", "tests/a.md", "trial/README.md", "tests/trial/b.md", ".local/src/c.md", "tests/.cache/d.md"):
        path = product / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x", encoding="utf-8")
    found = sorted(p.relative_to(product).as_posix() for p in herold._product_files(product))
    assert found == ["state.md", "tests/a.md", "tests/trial/b.md"]


def test_inventory_names_skipped_folders(tmp_path, capsys):
    names = [".git", "node_modules", ".venv", "venv", "dist", "build", "__pycache__", "worktrees", "Raw",
             "secrets", "product", ".claude", ".agents"]
    for name in names:
        touch(tmp_path, f"{name}/a.md")
    touch(tmp_path, "docs/product/strategy.md")
    out = inventory(tmp_path, capsys)
    for name in names:
        assert f"| {name} |" in out
        assert f"| {name} | 1 |" not in out
    assert "| docs/product | 1 |" in out


def test_inventory_skips_nested_checkouts(tmp_path, capsys):
    write(tmp_path, "state.md", state())  # a Polish project from before the field `language`
    touch(tmp_path, ".git", "gitdir: elsewhere")
    touch(tmp_path, ".giermek/work/run-1/.git", "gitdir: elsewhere")
    touch(tmp_path, ".giermek/work/run-1/docs/a.md")
    touch(tmp_path, ".giermek/runs/run-1/report.md")
    out = inventory(tmp_path, capsys)
    assert "| .giermek/work/run-1 | kopia robocza lub osobne repozytorium |" in out
    assert "run-1/docs" not in out
    assert "| .giermek/runs/run-1 | 1 |" in out


def test_inventory_skips_installed_libraries_but_not_a_folder_about_vendors(tmp_path, capsys):
    write(tmp_path, "state.md", state())  # a Polish project from before the field `language`
    touch(tmp_path, "server/vendor/autoload.php")
    touch(tmp_path, "server/vendor/lib/README.md")
    touch(tmp_path, "docs/vendor/umowy.md")
    out = inventory(tmp_path, capsys)
    assert "| server/vendor | cudze biblioteki |" in out
    assert "vendor/lib" not in out
    assert "| docs/vendor | 1 |" in out


def test_inventory_does_not_follow_links_out_of_the_project(tmp_path, capsys):
    outside = tmp_path / "outside"
    touch(outside, "other.md")
    project = tmp_path / "project"
    project.mkdir()
    link = project / "link"
    if sys.platform == "win32":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(outside)], check=True, capture_output=True)
    else:
        link.symlink_to(outside, target_is_directory=True)
    out = inventory(project, capsys)
    assert "| link | 1 |" not in out
    assert "| link |" in out


def test_script_runs_as_a_program_and_prints_utf8(tmp_path):
    env = {**os.environ, "PYTHONIOENCODING": "cp1250"}
    done = subprocess.run(
        [sys.executable, herold.__file__, "check", "--root", str(tmp_path)],
        capture_output=True, env=env,
    )
    assert done.returncode == 0
    assert "/herold:review" in done.stdout.decode("utf-8")


def test_check_and_inventory_end_with_the_released_version(tmp_path):
    import json
    import subprocess
    import sys
    from pathlib import Path

    plugin = Path(__file__).resolve().parents[1] / "plugins" / "herold"
    version = json.loads((plugin / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    for command in ("check", "inventory"):
        done = subprocess.run([sys.executable, str(plugin / "scripts" / "herold.py"), command, "--root", str(tmp_path)],
                              capture_output=True, encoding="utf-8")
        assert done.stdout.splitlines()[-1] == f"Herold {version}"


# A6 progress: what happened after the handoff. Zavisha and Orshak (formerly Giermek) files as those programs write them.

DOCX = b"invented docx bytes"
SHA = hashlib.sha256(DOCX).hexdigest()
NAME = "2026-11-23-kalendarz"


def handed(root, name=NAME, docx=DOCX, **kw):
    write(root, f"handoff/{name}.md", handoff(**{"check_on": "2027-02-01", **kw}))
    if docx is not None:
        (root / "product" / "handoff" / f"{name}.docx").write_bytes(docx)
    if not (root / "product" / "decisions.md").exists():
        write(root, "decisions.md", decisions(decision()))


def manifest(root, *entries):
    """(id, original name, sha256) in the block style yaml.safe_dump writes."""
    text = "sources:\n" + "".join(
        f"- id: {sid}\n  original_name: {original}\n  sha256: {sha}\n  kind: docx\n  date: '2026-11-25'\n"
        f"  privacy_level: rules\n  files:\n  - {sid}/{sid}.md\n" for sid, original, sha in entries)
    touch(root, "sources/manifest.yml", text)


def imported(root, sid="S-001"):
    manifest(root, (sid, f"{NAME}.docx", SHA))


def artifact(root, name, *tables, status="draft"):
    """One knowledge file; every table is a list of rows, the first row is the header."""
    text = f"---\nstatus: {status}\n---\n\n# Plik\n"
    for header, *rows in tables:
        text += "\n" + header + "\n" + "|---" * (header.count("|") - 1) + "|\n" + "".join(r + "\n" for r in rows)
    touch(root, f"knowledge/{name}", text)


PROBLEMS = "| ID | Problem | Who | Cost | Stated as | Evidence |"
GOALS = "| ID | Problem | Change | Current | Target | By when | Measure | Source |"
REQS = "| ID | Requirement | Priority | Stories | Goal | Verification | Source |"
STORIES = "| ID | As a | I want | So that | Goal | Epic | Priority | Source |"
CRITERIA = "| ID | Story | Path | Given | When | Then | Source |"


def described(root, source="S-001"):
    imported(root)
    artifact(root, "analysis/problems/kalendarz.md",
             [PROBLEMS, f'| PROB-001 | TAJNY OPIS | ROLE-001 | no data | | {source}#page-1 "cytat" |'])


def run_record(root, run="20261201-101500", status="done", criteria=("REQ-001",), body="", tool="giermek"):
    touch(root, f".{tool}/runs/{run}/state.json", json.dumps(
        {"run": run, "branch": f"{tool}/{run}", "status": status,
         "plan": [{"id": "T1", "title": "x", "criteria": list(criteria), "body": body, "check": ["x"]}],
         "tasks": {"T1": {"status": status, "red": "yes"}}}))


HEADER = ["HND", "plik", "decyzja", "zaimportowane", "opisane", "zbudowane", "check_on", "outcome"]


def progress(root, capsys, today=TODAY):
    capsys.readouterr()
    assert herold.main(["progress", "--root", str(root), "--today", today]) == 0
    out = capsys.readouterr().out
    lines = [herold.split_row(line) for line in out.splitlines() if line.startswith("|")]
    if not lines:
        return out, []
    assert lines[0] == HEADER
    return out, [dict(zip(HEADER, cells)) for cells in lines[2:]]


def only(root, capsys):
    _, rows = progress(root, capsys)
    assert len(rows) == 1
    return rows[0]


@pytest.mark.parametrize("make", [False, True])
def test_progress_without_handoffs_says_so(tmp_path, capsys, make):
    write(tmp_path, "state.md", state())  # a Polish project from before the field `language`
    if make:
        write(tmp_path, "claims.md", claims(claim()))
    out, rows = progress(tmp_path, capsys)
    assert rows == [] and "Brak przekazań" in out


def test_progress_without_zavisha_or_orshak_is_unknown_not_an_error(tmp_path, capsys):
    handed(tmp_path)
    row = only(tmp_path, capsys)
    assert row["HND"] == "HND-001"
    assert row["plik"] == f"product/handoff/{NAME}.md"
    assert row["decyzja"] == "DEC-001 (robimy)"
    for column in ("zaimportowane", "opisane", "zbudowane"):
        assert row[column].startswith("nie wiadomo")
    assert row["check_on"] == "2027-02-01" and row["outcome"] == "-"


@pytest.mark.parametrize("original,sha", [(f"{NAME}.docx", SHA), ("[OSOBA_1].docx", SHA)])
def test_progress_imported_is_proven_by_content(tmp_path, capsys, original, sha):
    handed(tmp_path)
    manifest(tmp_path, ("S-001", "inne.pdf", "0" * 64), ("S-002", original, sha))
    assert only(tmp_path, capsys)["zaimportowane"] == "tak: S-002 (sources/manifest.yml)"


def test_progress_reads_a_manifest_with_quotes_flow_lists_and_crlf(tmp_path, capsys):
    handed(tmp_path)
    touch(tmp_path, "sources/manifest.yml",
          f"sources:\r\n  - id: S-003\r\n    original_name: '{NAME}.docx'\r\n    sha256: '{SHA}'\r\n"
          "    files: [S-003/S-003.md]\r\n")
    assert only(tmp_path, capsys)["zaimportowane"].startswith("tak: S-003")


def test_progress_same_name_other_content_is_not_proof(tmp_path, capsys):
    handed(tmp_path)
    manifest(tmp_path, ("S-001", f"{NAME}.docx", "0" * 64))
    cell = only(tmp_path, capsys)["zaimportowane"]
    assert cell.startswith("nie wiadomo") and "S-001" in cell


def test_progress_without_the_docx_the_content_cannot_be_compared(tmp_path, capsys):
    handed(tmp_path, docx=None)
    manifest(tmp_path, ("S-001", f"{NAME}.docx", SHA))
    assert only(tmp_path, capsys)["zaimportowane"].startswith("nie wiadomo")


@pytest.mark.parametrize("text", ["sources: []\n", "sources:\n- id: S-001\n  original_name: a.pdf\n  sha256: 00\n"])
def test_progress_not_in_the_manifest_means_not_imported(tmp_path, capsys, text):
    handed(tmp_path)
    touch(tmp_path, "sources/manifest.yml", text)
    assert only(tmp_path, capsys)["zaimportowane"] == "nie (brak w sources/manifest.yml)"


@pytest.mark.parametrize("data", [b"\xff\xfe\x00zle", b"{ to nie jest manifest", b""])
def test_progress_malformed_manifest_is_unknown(tmp_path, capsys, data):
    handed(tmp_path)
    (tmp_path / "sources").mkdir()
    (tmp_path / "sources" / "manifest.yml").write_bytes(data)
    assert only(tmp_path, capsys)["zaimportowane"].startswith("nie wiadomo")


def test_progress_described_lists_ids_with_file_status_and_no_text(tmp_path, capsys):
    handed(tmp_path)
    described(tmp_path)
    artifact(tmp_path, "product.md",
             [GOALS, "| GOAL-001 | PROB-001 | TAJNY CEL | 1 | 2 | 2026-12-31 | m | ASSUMPTION |",
              "| GOAL-002 | PROB-009 | inny | 1 | 2 | 2026-12-31 | m | ASSUMPTION |"], status="approved")
    artifact(tmp_path, "analysis/requirements.md",
             [REQS, "| REQ-001 | TAJNE | must | US-001 | GOAL-001 | test | ASSUMPTION |",
              "| REQ-002 | inne | must | | GOAL-002 | test | ASSUMPTION |"])
    out, rows = progress(tmp_path, capsys)
    assert rows[0]["opisane"] == "PROB-001 (szkic), GOAL-001 (zatwierdzone), REQ-001 (szkic)"
    assert "TAJN" not in out


def test_progress_follows_stories_and_acceptance_criteria(tmp_path, capsys):
    handed(tmp_path)
    described(tmp_path)
    artifact(tmp_path, "analysis/user-stories/a.md",
             [STORIES, "| US-001 | a | b | c | GOAL-001 | | must | S-001#page-1 |"],
             [CRITERIA, "| AC-001 | US-001 | main | a | b | c | ASSUMPTION |"])
    run_record(tmp_path, criteria=["AC-001"])
    row = only(tmp_path, capsys)
    assert "AC-001 (szkic)" in row["opisane"]
    assert row["zbudowane"].startswith("tak: AC-001")


@pytest.mark.parametrize("source", ["US-001", "INS-001", "INT-001", "S-0010", "S-002"])
def test_progress_a_lookalike_id_is_not_a_citation(tmp_path, capsys, source):
    handed(tmp_path)
    described(tmp_path, source=source)
    assert only(tmp_path, capsys)["opisane"].startswith("nie (")


def test_progress_template_comments_and_rows_do_not_count(tmp_path, capsys):
    handed(tmp_path)
    imported(tmp_path)
    artifact(tmp_path, "analysis/problems/a.md",
             [PROBLEMS, "| PROB-NNN | a | b | c | | S-001#page-1 |",
              "<!--\n| PROB-007 | a | b | c | | S-001#page-1 |\n-->"])
    assert only(tmp_path, capsys)["opisane"].startswith("nie (")


def test_progress_unreadable_knowledge_file_makes_nothing_unknown(tmp_path, capsys):
    handed(tmp_path)
    imported(tmp_path)
    touch(tmp_path, "knowledge/product.md")
    (tmp_path / "knowledge" / "product.md").write_bytes("żółć".encode("cp1250"))
    out, rows = progress(tmp_path, capsys)
    assert rows[0]["opisane"].startswith("nie wiadomo")
    assert "knowledge/product.md" in out


@pytest.mark.parametrize("folder", ["private", "raw", "secrets"])
def test_progress_never_reads_forbidden_folders(tmp_path, capsys, folder):
    handed(tmp_path)
    imported(tmp_path)
    artifact(tmp_path, f"{folder}/a.md", [PROBLEMS, "| PROB-001 | a | b | c | | S-001#page-1 |"])
    assert only(tmp_path, capsys)["opisane"].startswith("nie (")


def built(root, capsys, **kw):
    handed(root)
    described(root)
    artifact(root, "analysis/requirements.md", [REQS, "| REQ-001 | a | must | | PROB-001 | test | S-001 |"])
    run_record(root, **kw)
    return only(root, capsys)["zbudowane"]


def test_progress_built_names_the_requirement_the_run_and_the_unknown_merge(tmp_path, capsys):
    assert built(tmp_path, capsys) == "tak: REQ-001 (przebieg 20261201-101500, na gałęzi; scalenie: nie wiadomo)"


def test_progress_a_run_may_name_the_handoff_itself(tmp_path, capsys):
    handed(tmp_path)
    run_record(tmp_path, criteria=["HND-001"])
    assert only(tmp_path, capsys)["zbudowane"].startswith("tak: HND-001")


@pytest.mark.parametrize("status", ["failed", "paused", "waiting", "running"])
def test_progress_an_unfinished_run_is_not_built(tmp_path, capsys, status):
    cell = built(tmp_path, capsys, status=status)
    assert cell.startswith("nieukończone") and status in cell


def test_progress_a_mention_in_the_plan_text_is_not_a_link(tmp_path, capsys):
    assert built(tmp_path, capsys, criteria=["G1"], body="REQ-001, HND-001").startswith("nie wiadomo")


@pytest.mark.parametrize("text", ["{", "[]", '{"status": "done", "plan": 5}',
                                  '{"status": "done", "plan": [1, {"criteria": "REQ-001"}]}'])
def test_progress_broken_run_record_is_no_proof_and_no_crash(tmp_path, capsys, text):
    handed(tmp_path)
    touch(tmp_path, ".giermek/runs/20261201-101500/state.json", text)
    assert only(tmp_path, capsys)["zbudowane"].startswith("nie wiadomo")


def test_progress_reads_runs_of_orshak(tmp_path, capsys):
    handed(tmp_path)
    run_record(tmp_path, criteria=["HND-001"], tool="orshak")
    assert only(tmp_path, capsys)["zbudowane"] == "tak: HND-001 (przebieg 20261201-101500, na gałęzi; scalenie: nie wiadomo)"


def test_runs_of_both_folders_are_one_list_in_the_order_of_the_run_names(tmp_path):
    for tool, run in [("orshak", "20261201-000000"), ("giermek", "20261202-000000"),
                      ("orshak", "20261203-000000"), ("giermek", "20261130-000000")]:
        run_record(tmp_path, run, tool=tool)
    names = [name for name, *_ in herold._runs(tmp_path, [])]
    assert names == ["20261130-000000", "20261201-000000", "20261202-000000", "20261203-000000"]


def test_an_unreadable_run_is_reported_with_its_real_path(tmp_path):
    touch(tmp_path, ".orshak/runs/20261201-000000/state.json", "{")
    touch(tmp_path, ".giermek/runs/20261202-000000/state.json", "{")
    unread: list[str] = []
    assert herold._runs(tmp_path, unread) == []
    assert unread == [".orshak/runs/20261201-000000/state.json", ".giermek/runs/20261202-000000/state.json"]


@pytest.mark.parametrize("check_on,shown", [
    ("2026-12-22", "2026-12-22 (minął)"), (TODAY, TODAY), ("", "brak danych"), ("jan@firma.example", "nie wiadomo")])
def test_progress_check_on(tmp_path, capsys, check_on, shown):
    handed(tmp_path, check_on=check_on)
    assert only(tmp_path, capsys)["check_on"] == shown


@pytest.mark.parametrize("outcome,shown", [
    ("nieosiągnięty: 4 firmy, 2026-12-21, Jan Testowy", "nieosiągnięty"),
    ("osiągnięty, 5, 2026-12-21, jan@firma.example", "osiągnięty"),
    ("Jan mówi, że dobrze", "wpisany bez werdyktu"), ("", "-")])
def test_progress_outcome_shows_the_verdict_only(tmp_path, capsys, outcome, shown):
    handed(tmp_path, outcome=outcome)
    out, rows = progress(tmp_path, capsys)
    assert rows[0]["outcome"] == shown and "Jan" not in out and "@" not in out


def test_progress_broken_handoff_gets_a_row_and_the_others_still_show(tmp_path, capsys):
    handed(tmp_path)
    write(tmp_path, "handoff/a.md", "bez nagłówka")
    (tmp_path / "product" / "handoff" / "b.md").write_bytes("żółć".encode("cp1250"))
    _, rows = progress(tmp_path, capsys)
    assert [r["HND"] for r in rows] == ["HND-001", "?", "?"]


def test_progress_ends_with_the_version_and_writes_nothing(tmp_path, capsys):
    handed(tmp_path)
    described(tmp_path)
    run_record(tmp_path)
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    out, _ = progress(tmp_path, capsys)
    assert out.splitlines()[-1].startswith("Herold ")
    assert {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == before


def test_progress_bad_today_exits_2(tmp_path):
    assert herold.main(["progress", "--root", str(tmp_path), "--today", "jutro"]) == 2


@pytest.mark.parametrize("name,text", [
    ("domain.md", "| ID | Rule | Source |\n|---|---|---|\n| RULE-002 | a | S-001#page-1 |\n"),
    ("analysis/research/a.md", "| ID | Theme | Evidence |\n|---|---|---|\n| THM-001 | a | S-001#page-1 |\n"),
    ("product.md", "---\nsources: [S-001]\n---\n"),
])
def test_progress_a_citation_elsewhere_is_not_a_no(tmp_path, capsys, name, text):
    handed(tmp_path)
    imported(tmp_path)
    touch(tmp_path, f"knowledge/{name}", text)
    assert only(tmp_path, capsys)["opisane"].startswith("nie wiadomo (knowledge/ wymienia S-001")


def test_progress_a_goal_that_only_quotes_a_number_does_not_pass_the_link_on(tmp_path, capsys):
    handed(tmp_path)
    imported(tmp_path)
    artifact(tmp_path, "product.md",
             [GOALS, "| GOAL-001 | PROB-009 | a | 38% (S-001#page-2) | 25% | 2026-12-31 | m | ASSUMPTION |"])
    artifact(tmp_path, "analysis/requirements.md", [REQS, "| REQ-009 | a | must | | GOAL-001 | test | ASSUMPTION |"])
    run_record(tmp_path, criteria=["REQ-009"])
    row = only(tmp_path, capsys)
    assert row["opisane"] == "GOAL-001 (szkic)"
    assert row["zbudowane"].startswith("nie wiadomo")


def test_progress_a_row_with_its_own_other_source_does_not_inherit(tmp_path, capsys):
    handed(tmp_path)
    described(tmp_path)
    artifact(tmp_path, "analysis/requirements.md",
             [REQS, "| REQ-001 | a | must | | PROB-001 | test | S-002#page-1 |",
              "| REQ-002 | b | must | | PROB-001 | test | INT-001@00:01:02 |"])
    assert only(tmp_path, capsys)["opisane"] == "PROB-001 (szkic)"


def test_progress_without_the_docx_an_entry_without_a_hash_matches_nothing(tmp_path, capsys):
    handed(tmp_path, docx=None)
    touch(tmp_path, "sources/manifest.yml", "sources:\n- id: S-007\n  original_name: unrelated.pdf\n")
    assert only(tmp_path, capsys)["zaimportowane"].startswith("nie wiadomo")


@pytest.mark.parametrize("second", [
    f"- {{id: S-002, original_name: {NAME}.docx, sha256: {SHA}}}\n",
    "- id: S-002\n  original_name: cut.docx\n",
    f"- original_name: {NAME}.docx\n  id: S-002\n  sha256: {SHA}\n",
])
def test_progress_a_partly_understood_manifest_never_says_no(tmp_path, capsys, second):
    handed(tmp_path)
    touch(tmp_path, "sources/manifest.yml",
          "sources:\n- id: S-001\n  original_name: a.pdf\n  sha256: " + "0" * 64 + "\n" + second)
    assert only(tmp_path, capsys)["zaimportowane"] == "nie wiadomo (sources/manifest.yml odczytany tylko częściowo)"


@pytest.mark.parametrize("task,record", [
    ({}, {"criteria": {"REQ-001": []}}), ({"no_test": "a"}, {}), ({"check": []}, {}),
    ({}, {"red": "no"}), ({}, {"red": "not asked"}),
])
def test_progress_says_when_no_test_proves_the_build(tmp_path, capsys, task, record):
    handed(tmp_path)
    described(tmp_path)
    touch(tmp_path, ".giermek/runs/20261201-101500/state.json", json.dumps({
        "status": "done", "plan": [{"id": "T1", "criteria": ["HND-001"] if not task and "criteria" not in record
                                    else ["REQ-001", "HND-001"], "check": ["x"], **task}],
        "tasks": {"T1": {"status": "done", **record}}}))
    assert "bez dowodu w testach" in only(tmp_path, capsys)["zbudowane"]


def test_progress_a_tested_build_has_no_such_note(tmp_path, capsys):
    handed(tmp_path)
    touch(tmp_path, ".giermek/runs/20261201-101500/state.json", json.dumps({
        "status": "done", "plan": [{"id": "T1", "criteria": ["HND-001"], "check": ["x"]}],
        "tasks": {"T1": {"status": "done", "red": "yes", "criteria": {"HND-001": ["tests/a.py"]}}}}))
    assert "bez dowodu" not in only(tmp_path, capsys)["zbudowane"]


def test_progress_outcome_brak_danych_is_no_outcome(tmp_path, capsys):
    handed(tmp_path, outcome="brak danych")
    assert only(tmp_path, capsys)["outcome"] == "-"

# A7 the Polish output is that of 0.3.0, word for word. The project's state.md has no `language` field.

def polish_project(root):
    write(root, "state.md", state(reviewed="2026-12-10", stage="koniec"))
    write(root, "claims.md", claims(
        claim("CLM-001", kind="pewnik", state="chyba"),
        claim("CLM-002", level="3"),
        claim("CLM-003", "deklaracja", source=""),
        claim("CLM-004", "wniosek", "przemyślenia", "-", "-"),
        claim("CLM-005", checked="-"),
        claim("CLM-006", valid="2026-12-01"),
        claim("CLM-007", checked="2026-12-01", valid="przegląd"),
        claim("CLM-008", state="obalone"),
        claim("CLM-009", "wniosek", "CLM-006, CLM-008", "-", "-"),
        hypothesis("CLM-010", level="7"),
        "| CLM-011 | za mało |",
        claim("ABC"),
        claim("CLM-002"),
    ))
    write(root, "decisions.md", decisions(
        "| DEC-001 | wczoraj | może | Rzecz | nowość | CLM-099 | - | brak danych |",
        decision("DEC-002", evidence="CLM-010"),
        decision("DEC-003", novelty="nowy produkt", evidence="CLM-010", reason="brak danych"),
    ))
    write(root, "market.md", "# Rynek\nCLM-050\n")
    write(root, "tests/a.md", make_test(status="gotowy", result="super", frozen="dawno"))
    write(root, "tests/b.md", make_test("TST-002", status="zakończony"))
    write(root, "tests/c.md", frozen_test(tid="TST-003", part=frozen_part(due="2026-12-01")))
    write(root, "tests/d.md", make_test("TST-x", status="zamrożony"))
    write(root, "handoff/a.md", handoff(measure="brak danych", check_on="2026-12-01"))
    write(root, "handoff/b.md", handoff("HND-002", check_on="kiedyś", outcome="dobrze"))


def printed(root, capsys, *argv):
    capsys.readouterr()
    code = herold.main([*argv, "--root", str(root)])
    out, err = capsys.readouterr()
    return code, out, err


def test_polish_check_without_language_is_unchanged(tmp_path, capsys):
    polish_project(tmp_path)
    _, rows = run_check(tmp_path, capsys)
    assert ["|".join(row) for row in rows] == POLISH_CHECK


def freeze_answer(root, capsys, **kw):
    write(root, "tests/a.md", make_test(**kw))
    return printed(root, capsys, "freeze", "product/tests/a.md")


@pytest.mark.parametrize("kw,message", [
    ({"status": "zamrożony"}, "Test jest już zamrożony. Zmieniony próg to nowy test z polem previous."),
    ({"tid": "X"}, "To nie jest plik testu (format: 1, id: TST-NNN)."),
    ({"part": frozen_part("", "", "brak danych", "")}, "Puste pola: Hipoteza, Kogo pytamy, Próg, Termin."),
    ({"part": frozen_part(hyp="zapłacą")}, "Hipoteza musi wskazywać twierdzenie CLM-NNN."),
    ({"part": frozen_part(due="jutro")}, "Termin musi być datą RRRR-MM-DD."),
])
def test_polish_freeze_answers_are_unchanged(tmp_path, capsys, kw, message):
    write(tmp_path, "state.md", state())
    assert freeze_answer(tmp_path, capsys, **kw) == (1, "", message + "\n")


def test_polish_freeze_success_and_frozen_fingerprint_are_unchanged(tmp_path, capsys):
    write(tmp_path, "state.md", state())
    assert freeze_answer(tmp_path, capsys) == (0, "Zamrożony TST-001: próg i termin zapisane.\n", "")
    meta, _ = herold.parse_frontmatter((tmp_path / "product" / "tests" / "a.md").read_text(encoding="utf-8"))
    assert meta["status"] == "zamrożony"
    assert meta["fingerprint"] == FINGERPRINT


def test_polish_frozen_test_from_before_still_passes_check(tmp_path, capsys):
    write(tmp_path, "state.md", state())
    write(tmp_path, "claims.md", claims(hypothesis()))
    write(tmp_path, "tests/a.md", make_test(status="zamrożony", frozen="2026-12-01", print_=FINGERPRINT))
    assert run_check(tmp_path, capsys)[1][0][1] == "ok"


def test_polish_usage_and_refusals_are_unchanged(tmp_path, capsys):
    write(tmp_path, "state.md", state())
    assert printed(tmp_path, capsys, "new", "test") == (
        2, "", "Podaj --name złożone z małych liter a-z, cyfr i myślników.\n")
    assert printed(tmp_path, capsys, "new", "claims", "--name", "a") == (2, "", "--name nie dotyczy pliku claims.\n")
    assert printed(tmp_path, capsys, "check", "--today", "x") == (2, "", "--today musi być datą RRRR-MM-DD.\n")
    assert printed(tmp_path, capsys, "freeze", "nie-ma.md") == (2, "", "Nie ma pliku nie-ma.md.\n")
    assert printed(tmp_path, capsys, "new", "state") == (
        1, "", f"Plik {tmp_path / 'product' / 'state.md'} już istnieje, nie nadpisuję.\n")


def test_polish_inventory_and_empty_progress_are_unchanged(tmp_path, capsys):
    write(tmp_path, "state.md", state())
    out = printed(tmp_path, capsys, "inventory")[1]
    assert "| folder | dokumenty | najnowsza zmiana |" in out
    assert "| pominięty folder | powód |" in out and "| product | pomijany z zasady |" in out
    assert printed(tmp_path, capsys, "progress")[1].startswith("Brak przekazań w product/handoff/.\n")


def test_polish_progress_without_language_is_unchanged(tmp_path, capsys):
    write(tmp_path, "state.md", state())
    handed(tmp_path, check_on="2026-12-01", outcome="dobrze")
    handed(tmp_path, name="b", docx=None, hid="HND-002", check_on="brak danych")
    described(tmp_path)
    run_record(tmp_path)
    run_record(tmp_path, run="r2", status="failed", criteria=["PROB-001", "HND-002"])
    artifact(tmp_path, "analysis/requirements.md", [REQS, "| REQ-001 | a | must | | PROB-001 | test | S-001 |"])
    touch(tmp_path, "knowledge/x.md")
    (tmp_path / "knowledge" / "x.md").write_bytes("żółć".encode("cp1250"))
    out, _ = progress(tmp_path, capsys)
    assert out.splitlines()[:-2] == POLISH_PROGRESS


POLISH_CHECK = ['herold.format|error|Brak `format: 1` w nagłówku pliku.|product/market.md',
 'herold.format|error|Wiersz ma 2 komórek zamiast 8.|product/claims.md:20',
 'herold.value|error|ID „ABC” nie ma postaci CLM-NNN.|product/claims.md:21',
 'herold.id|error|CLM-002 występuje drugi raz (także product/claims.md:11).|product/claims.md:22',
 'herold.value|error|id „TST-x” nie ma postaci TST-NNN.|product/tests/d.md',
 'herold.id|error|Wskazany CLM-099 nie istnieje.|product/decisions.md',
 'herold.id|error|Wskazany CLM-050 nie istnieje.|product/market.md',
 'herold.value|error|stage: „koniec”; dozwolone: pomysł, sprawdzanie problemu, sprawdzanie rozwiązania, pierwsi '
 'płacący, wzrost.|product/state.md',
 'herold.value|error|Rodzaj: „pewnik”; dozwolone: fakt, deklaracja, wniosek, hipoteza.|product/claims.md:10',
 'herold.value|error|Stan: „chyba”; dozwolone: aktualne, do sprawdzenia, do testu, potwierdzone, '
 'obalone.|product/claims.md:10',
 'herold.value|error|Dowód (0-4) wpisuje się tylko przy hipotezie.|product/claims.md:11',
 'herold.claim-source|error|CLM-003: deklaracja bez źródła.|product/claims.md:12',
 'herold.claim-source|error|CLM-004: wniosek musi wskazywać twierdzenia CLM-NNN.|product/claims.md:13',
 'herold.claim-date|error|CLM-005: brak poprawnej daty Sprawdzono lub Ważne do.|product/claims.md:14',
 'herold.claim-expired|warning|CLM-006: ważne do 2026-12-01.|product/claims.md:15',
 'herold.claim-expired|warning|CLM-007: nie sprawdzono przy ostatnim przeglądzie.|product/claims.md:16',
 'herold.value|error|Dowód: „7”; dozwolone: 0, 1, 2, 3, 4.|product/claims.md:19',
 'herold.inference-stale|warning|CLM-009: wniosek opiera się na CLM-006, który stracił '
 'ważność.|product/claims.md:18',
 'herold.inference-stale|warning|CLM-009: wniosek opiera się na CLM-008, który ma stan '
 '„obalone”.|product/claims.md:18',
 'herold.value|error|Decyzja: „może”; dozwolone: robimy, sprawdzamy, odpuszczamy.|product/decisions.md:8',
 'herold.value|error|Nowość: „nowość”; dozwolone: nowy produkt, nowa grupa, funkcja.|product/decisions.md:8',
 'herold.value|error|Data nie ma postaci RRRR-MM-DD.|product/decisions.md:8',
 'herold.decision-owner|error|DEC-001: nie wpisano, kto zdecydował.|product/decisions.md:8',
 'herold.decision-evidence|error|DEC-002: „robimy” wymaga nieobalonej hipotezy z dowodem co najmniej 2 albo '
 'powodu w „Mimo braku dowodu, bo”.|product/decisions.md:9',
 'herold.decision-evidence|error|DEC-003: „robimy” wymaga nieobalonej hipotezy z dowodem co najmniej 3 albo '
 'powodu w „Mimo braku dowodu, bo”.|product/decisions.md:10',
 'herold.outcome-unmeasurable|warning|Nie da się potem ocenić skutku, brakuje: measure.|product/handoff/a.md',
 'herold.outcome-due|warning|Skutek miał być sprawdzony 2026-12-01, a outcome jest pusty.|product/handoff/a.md',
 'herold.outcome-verdict|warning|outcome ma zaczynać się od: osiągnięty, nieosiągnięty, '
 'nierozstrzygnięty.|product/handoff/b.md',
 'herold.value|error|check_on nie jest datą RRRR-MM-DD.|product/handoff/b.md',
 'herold.value|error|status: „gotowy”; dozwolone: szkic, zamrożony, zakończony.|product/tests/a.md',
 'herold.value|error|result: „super”; dozwolone: zaliczony, niezaliczony, nierozstrzygnięty.|product/tests/a.md',
 'herold.value|error|frozen nie jest datą RRRR-MM-DD.|product/tests/a.md',
 'herold.test-result|error|Zakończony test musi mieć result i być wcześniej zamrożony.|product/tests/b.md',
 'herold.test-overdue|warning|Termin testu minął 2026-12-01.|product/tests/c.md',
 'herold.threshold-changed|error|Hipoteza, próg lub termin różnią się od zamrożonych. Zmiana to nowy test z '
 'polem previous.|product/tests/d.md']
POLISH_PROGRESS = ['| HND | plik | decyzja | zaimportowane | opisane | zbudowane | check_on | outcome |',
 '|---|---|---|---|---|---|---|---|',
 '| HND-001 | product/handoff/2026-11-23-kalendarz.md | DEC-001 (robimy) | tak: S-001 (sources/manifest.yml) | '
 'PROB-001 (szkic), REQ-001 (szkic) | tak: REQ-001 (przebieg 20261201-101500, na gałęzi; scalenie: nie wiadomo); '
 'nieukończone: PROB-001 (przebieg r2, stan failed) | 2026-12-01 (minął) | wpisany bez werdyktu |',
 '| HND-002 | product/handoff/b.md | DEC-001 (robimy) | nie wiadomo (brak pliku .docx do porównania) | nie '
 'wiadomo (brak potwierdzonego importu) | nieukończone: HND-002 (przebieg r2, stan failed) | brak danych | - |',
 '',
 'Nie odczytano: knowledge/x.md.']
FINGERPRINT = "a8c09eadebf0efc1d70eaeea3548a7f4f84c3b3a03ceb7c4b00ad77e2380e42d"


# A8 the language of a project

ENGLISH_TEMPLATES = TEMPLATES.parent / "en"


def template_text(language, kind):
    return (TEMPLATES.parent / language / f"{kind}.md").read_text(encoding="utf-8")


def with_language(language):
    return f"---\nformat: 1\nlanguage: {language}\n---\n"


@pytest.mark.parametrize("language", ["en", "pl"])
def test_language_of_state_md_wins_over_headings(tmp_path, language):
    write(tmp_path, "state.md", with_language(language) + "# Stan produktu\n")
    write(tmp_path, "claims.md", "# Register of claims\n")
    assert herold.project_language(tmp_path) == language


@pytest.mark.parametrize("head", ["---\nformat: 1\n---\n", "---\nformat: 1\nlanguage: \n---\n",
                                  "---\nformat: 1\nlanguage: de\n---\n", "no frontmatter\n"])
def test_state_md_without_a_known_language_is_polish(tmp_path, head):
    write(tmp_path, "state.md", head + "# Product state\n")
    assert herold.project_language(tmp_path) == "pl"


@pytest.mark.parametrize("language", ["en", "pl"])
@pytest.mark.parametrize("kind", ["claims", "market", "focus", "buyer", "decisions", "handoff", "test"])
def test_language_without_state_md_comes_from_the_heading(tmp_path, language, kind):
    folder = {"test": "tests/a.md", "handoff": "handoff/a.md"}.get(kind, f"{kind}.md")
    write(tmp_path, folder, "\ufeff" + template_text(language, kind).replace("\n", "\r\n"))
    assert herold.project_language(tmp_path) == language


def test_language_of_a_project_without_herold_files_is_english(tmp_path):
    assert herold.project_language(tmp_path) == "en"
    write(tmp_path, "private/claims.md", "# Rejestr twierdzeń\n")
    write(tmp_path, "trial/README.md", "# Rynek\n")
    write(tmp_path, "notes.md", "# Rynek\n")
    write(tmp_path, "claims.md", "# Something else\n<!--\n# Rejestr twierdzeń\n-->\n")
    assert herold.project_language(tmp_path) == "en"


def test_check_reports_an_unknown_language(tmp_path, capsys):
    write(tmp_path, "state.md", with_language("de"))
    code, rows = run_check(tmp_path, capsys)
    assert code == 1 and [r[:3] for r in rows] == [["herold.value", "error", "language: „de”; dozwolone: en, pl."]]


@pytest.mark.parametrize("language", ["en", "pl"])
@pytest.mark.parametrize("kind", ["state", "claims", "market", "focus", "buyer", "decisions", "test", "handoff"])
def test_new_takes_the_asked_language(tmp_path, language, kind):
    named = ["--name", "a"] if kind in ("test", "handoff") else []
    assert herold.main(["new", kind, *named, "--language", language, "--root", str(tmp_path)]) == 0
    made = next(p for p in (tmp_path / "product").rglob("*.md")).read_text(encoding="utf-8")
    template = template_text(language, kind)
    expected = template.replace("updated: \n", f"updated: {date.today().isoformat()}\n")
    assert made == expected.replace("TST-NNN", "TST-001", 1).replace("HND-NNN", "HND-001", 1)


@pytest.mark.parametrize("have,asked", [("en", "pl"), ("pl", "en")])
def test_new_refuses_another_language_than_the_project_has(tmp_path, capsys, have, asked):
    herold.main(["new", "state", "--language", have, "--root", str(tmp_path)])
    code, out, err = printed(tmp_path, capsys, "new", "claims", "--language", asked)
    assert code == 1 and out == "" and have in err and asked in err
    assert not (tmp_path / "product" / "claims.md").exists()
    assert err.startswith("The project" if have == "en" else "Język projektu")


def test_new_refuses_another_language_than_the_old_project_without_the_field(tmp_path, capsys):
    write(tmp_path, "state.md", state())
    assert printed(tmp_path, capsys, "new", "claims", "--language", "en")[0] == 1
    assert printed(tmp_path, capsys, "new", "claims", "--language", "pl")[0] == 0


@pytest.mark.parametrize("language", ["en", "pl"])
def test_new_follows_the_language_of_the_project(tmp_path, language):
    herold.main(["new", "state", "--language", language, "--root", str(tmp_path)])
    herold.main(["new", "claims", "--root", str(tmp_path)])
    assert (tmp_path / "product" / "claims.md").read_text(encoding="utf-8") == template_text(language, "claims")


def test_new_language_must_be_en_or_pl(tmp_path):
    assert herold.main(["new", "claims", "--language", "de", "--root", str(tmp_path)]) == 2
    assert not (tmp_path / "product").exists()


# A9 one table of messages, both languages

def placeholders(text):
    return sorted(f"{name}:{spec}" for _, name, spec, _ in string.Formatter().parse(text) if name is not None)


def test_every_message_has_both_texts_with_the_same_placeholders():
    assert herold.MESSAGES
    for key, pair in herold.MESSAGES.items():
        assert len(pair) == 2 and all(pair), key
        assert placeholders(pair[0]) == placeholders(pair[1]), key


def test_every_message_is_used_and_every_used_message_exists():
    source = Path(herold.__file__).read_text(encoding="utf-8")
    source = source[source.index("\n# ---------------------------------------------------------------- parsing"):]
    for key in herold.MESSAGES:
        assert f'"{key}"' in source, key


def test_errors_before_the_language_is_known_are_english(tmp_path, capsys):
    code, _, err = printed(tmp_path / "missing", capsys, "check")
    assert code == 2 and err.startswith("There is no folder ")


# A10 English projects. The Polish fixtures above, translated word by word.

HEADERS = {
    "| ID | Twierdzenie | Rodzaj | Źródło | Sprawdzono | Ważne do | Dowód | Stan |":
        "| ID | Claim | Kind | Source | Checked | Valid until | Evidence | State |",
    "| ID | Data | Decyzja | Czego dotyczy | Nowość | Dowody | Mimo braku dowodu, bo | Kto zdecydował |":
        "| ID | Date | Decision | About | Novelty | Evidence | Despite missing evidence, because | Decided by |",
    "# Rejestr": "# Register of claims",
    "# Przekazanie": "# Handoff",
}
WORDS = dict((polish, english) for pairs in vocabulary.VALUES.values() for english, polish in pairs)
WORD = re.compile(r"\b(" + "|".join(sorted(map(re.escape, WORDS), key=len, reverse=True)) + r")\b")


def english(text):
    part = herold.FROZEN.search(text)
    for polish, translated in HEADERS.items():
        text = text.replace(polish, translated)
    text = WORD.sub(lambda m: WORDS[m.group()], text)
    if part:  # a fingerprint that matched still matches; one that did not still does not
        text = text.replace(herold.fingerprint(part.group(1)),
                            herold.fingerprint(herold.FROZEN.search(text).group(1)))
    return text


def write_english(root, files):
    for name, text in files.items():
        if name == "state.md":
            text = english(text).replace("format: 1\n", "format: 1\nlanguage: en\n")
        write(root, name, english(text))
    if "state.md" not in files:
        write(root, "state.md", with_language("en"))


def no_polish(text):
    text = re.sub(r"“[^”]*”", "", text)  # quoted data of the file
    assert not re.search("[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ„]", text), text
    assert not any(re.search(rf"\b{re.escape(p)}\b", text) for p, e in WORDS.items() if p != e), text


@pytest.mark.parametrize("check,status,bad,good", CASES, ids=ids(CASES))
def test_check_reports_the_problem_in_an_english_project(tmp_path, capsys, check, status, bad, good):
    write_english(tmp_path, bad)
    code, rows = run_check(tmp_path, capsys)
    if check == "herold.inference-stale":
        rows = [r for r in rows if r[0] != "herold.claim-expired"]
    assert [(r[0], r[1]) for r in rows] == [(check, status)], rows
    no_polish(rows[0][2])
    assert code == (1 if status == "error" else 0)


@pytest.mark.parametrize("check,status,bad,good", CASES, ids=ids(CASES))
def test_check_passes_the_twin_in_an_english_project(tmp_path, capsys, check, status, bad, good):
    write_english(tmp_path, good)
    code, rows = run_check(tmp_path, capsys)
    assert [r[1] for r in rows] == ["ok"] and code == 0, rows


def test_check_lists_english_values_in_an_english_project(tmp_path, capsys):
    write_english(tmp_path, {"claims.md": claims(claim(kind="pewnik"))})
    _, rows = run_check(tmp_path, capsys)
    assert rows[0][2] == "Kind: “pewnik”; allowed: fact, statement, inference, hypothesis."


def test_check_every_message_of_a_broken_english_project(tmp_path, capsys):
    polish_project(tmp_path)
    for path in (tmp_path / "product").rglob("*.md"):
        path.write_text(english(path.read_text(encoding="utf-8")), encoding="utf-8")
    path = tmp_path / "product" / "state.md"
    path.write_text(path.read_text(encoding="utf-8").replace("format: 1\n", "format: 1\nlanguage: en\n"),
                    encoding="utf-8")
    _, rows = run_check(tmp_path, capsys)
    assert len(rows) == len(POLISH_CHECK)
    assert [r[:2] for r in rows] == [row.split("|")[:2] for row in POLISH_CHECK]
    for row in rows:
        no_polish(row[2].replace("Rzecz", ""))


def test_check_without_any_file_is_english(tmp_path, capsys):
    _, rows = run_check(tmp_path, capsys)
    assert rows[0][2] == "There is no product/ folder. Start with /herold:review."


@pytest.mark.parametrize("language", ["en", "pl"])
def test_mixed_languages_in_one_project_do_not_crash(tmp_path, capsys, language):
    write(tmp_path, "state.md", f"---\nformat: 1\nlanguage: {language}\nstage: idea\nreviewed: 2026-12-10\n---\n")
    write(tmp_path, "claims.md", claims(
        claim("CLM-001", kind="fact", state="aktualne", valid="review", checked="2026-12-11"),
        claim("CLM-002", kind="hipoteza", level="3", state="confirmed", source="-", checked="-", valid="-")))
    write(tmp_path, "decisions.md", decisions(
        decision(what="build", novelty="nowy produkt", evidence="CLM-002", who="owner")))
    part = "\nHipoteza: CLM-002\nWho we ask: a\nPróg: 1\nDeadline: 2027-01-31\n"
    write(tmp_path, "tests/a.md", make_test(status="draft", part=part))
    write(tmp_path, "handoff/a.md", handoff(outcome="met, 3, 2026-12-21, owner"))
    assert freeze(tmp_path, "product/tests/a.md") == 0
    code, rows = run_check(tmp_path, capsys)
    assert code == 0 and [r[1] for r in rows] == ["ok"], rows
    meta, _ = herold.parse_frontmatter((tmp_path / "product" / "tests" / "a.md").read_text(encoding="utf-8"))
    assert meta["status"] == ("frozen" if language == "en" else "zamrożony")


def english_part(hyp="CLM-001", who="analysts", threshold="3 of 8", due="2027-01-31"):
    return f"\nHypothesis: {hyp}\nWho we ask: {who}\nThreshold: {threshold}\nDeadline: {due}\n"


@pytest.mark.parametrize("part,message", [
    (english_part("", "unknown", "no data", "brak danych"), "Empty fields: Hypothesis, Threshold, Deadline."),
    (english_part(hyp="they will pay"), "Hypothesis must point to a claim CLM-NNN."),
    (english_part(due="tomorrow"), "Deadline must be a date YYYY-MM-DD."),
])
def test_freeze_refusals_in_english(tmp_path, capsys, part, message):
    write(tmp_path, "state.md", with_language("en"))
    assert freeze_answer(tmp_path, capsys, status="draft", part=part) == (1, "", message + "\n")


@pytest.mark.parametrize("word", ["no data", "brak danych"])
def test_both_words_for_no_data_count_as_empty(tmp_path, capsys, word):
    write_english(tmp_path, {"claims.md": claims(claim()),
                             "decisions.md": decisions(decision(what="build", reason=word, who=word))})
    _, rows = run_check(tmp_path, capsys)
    assert [r[0] for r in rows] == ["herold.decision-owner", "herold.decision-evidence"]


def test_freeze_in_an_english_project(tmp_path, capsys):
    write(tmp_path, "state.md", with_language("en"))
    assert freeze_answer(tmp_path, capsys, status="draft", part=english_part()) == (
        0, "Frozen TST-001: the threshold and the deadline are saved.\n", "")
    meta, _ = herold.parse_frontmatter((tmp_path / "product" / "tests" / "a.md").read_text(encoding="utf-8"))
    assert meta["status"] == "frozen" and meta["fingerprint"] == herold.fingerprint(english_part())
    assert printed(tmp_path, capsys, "freeze", "product/tests/a.md")[0] == 1


def test_inventory_in_english(tmp_path, capsys):
    touch(tmp_path, "product/a.md")
    touch(tmp_path, "docs/a.md")
    out = inventory(tmp_path, capsys)
    assert "| folder | documents | newest change |" in out
    assert "| skipped folder | reason |" in out and "| product | skipped by rule |" in out


def test_progress_in_english(tmp_path, capsys):
    write(tmp_path, "state.md", with_language("en"))
    handed(tmp_path, check_on="2026-12-01", outcome="nieosiągnięty, 1, 2026-12-02, Jan")
    handed(tmp_path, name="b", docx=None, hid="HND-002", check_on="brak danych", outcome="great")
    described(tmp_path)
    run_record(tmp_path)
    run_record(tmp_path, run="r2", status="failed", criteria=["PROB-001", "HND-002"])
    artifact(tmp_path, "analysis/requirements.md", [REQS, "| REQ-001 | a | must | | PROB-001 | test | S-001 |"])
    out = printed(tmp_path, capsys, "progress", "--today", TODAY)[1]
    assert out.splitlines()[:-2] == [
        "| HND | file | decision | imported | described | built | check_on | outcome |",
        "|---|---|---|---|---|---|---|---|",
        f"| HND-001 | product/handoff/{NAME}.md | DEC-001 (build) | yes: S-001 (sources/manifest.yml) | "
        "PROB-001 (draft), REQ-001 (draft) | yes: REQ-001 (run 20261201-101500, on a branch; merged: unknown); "
        "unfinished: PROB-001 (run r2, status failed) | 2026-12-01 (past) | missed |",
        "| HND-002 | product/handoff/b.md | DEC-001 (build) | unknown (no .docx file to compare) | "
        "unknown (no confirmed import) | unfinished: HND-002 (run r2, status failed) | no data | "
        "entered without a verdict |",
    ]


def test_progress_without_handoffs_in_english(tmp_path, capsys):
    out, rows = printed(tmp_path, capsys, "progress")[1], None
    assert out.startswith("No handoffs in product/handoff/.\n")


@pytest.mark.parametrize("name", ["tests/raw/a.md", "tests/secrets/a.md", "handoff/private/a.md", "tests/old/a.md"])
def test_language_is_read_only_from_files_where_herold_writes_them(tmp_path, name):
    write(tmp_path, name, "# Rynek\n")
    assert herold.project_language(tmp_path) == "en"
