import hashlib
import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

import herold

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
    assert herold.main(["new", kind, "--root", str(tmp_path)]) == 0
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
        assert herold.main(["new", kind, "--name", name, "--root", str(tmp_path)]) == 0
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
    touch(tmp_path, ".git", "gitdir: elsewhere")
    touch(tmp_path, ".giermek/work/run-1/.git", "gitdir: elsewhere")
    touch(tmp_path, ".giermek/work/run-1/docs/a.md")
    touch(tmp_path, ".giermek/runs/run-1/report.md")
    out = inventory(tmp_path, capsys)
    assert "| .giermek/work/run-1 | kopia robocza lub osobne repozytorium |" in out
    assert "run-1/docs" not in out
    assert "| .giermek/runs/run-1 | 1 |" in out


def test_inventory_skips_installed_libraries_but_not_a_folder_about_vendors(tmp_path, capsys):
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


# A6 progress: what happened after the handoff. Zavisha and Giermek files as those programs write them.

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


def run_record(root, run="20261201-101500", status="done", criteria=("REQ-001",), body=""):
    touch(root, f".giermek/runs/{run}/state.json", json.dumps(
        {"run": run, "branch": f"giermek/{run}", "status": status,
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
    if make:
        write(tmp_path, "claims.md", claims(claim()))
    out, rows = progress(tmp_path, capsys)
    assert rows == [] and "Brak przekazań" in out


def test_progress_without_zavisha_or_giermek_is_unknown_not_an_error(tmp_path, capsys):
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
