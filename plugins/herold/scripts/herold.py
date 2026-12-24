# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Herold's script: what a model must not be trusted with (dates, IDs, fingerprints, files).

Formats and commands: ../references/formats.md.
"""

import argparse
import hashlib
import io
import json
import os
import re
import sys
import zipfile
from datetime import date, datetime
from pathlib import Path
from xml.sax.saxutils import escape

from vocabulary import LANGUAGES, VALUES, canonical, shown

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
MANIFEST = TEMPLATES.parent / ".claude-plugin" / "plugin.json"
SINGLE = ("state", "claims", "market", "focus", "buyer", "decisions")
NAMED = {"test": ("tests", "TST"), "handoff": ("handoff", "HND")}

CLAIMS_MARKER = "<!-- herold:claims -->"
DECISIONS_MARKER = "<!-- herold:decisions -->"
FROZEN = re.compile(r"<!-- herold:frozen:start -->(.*?)<!-- herold:frozen:end -->", re.DOTALL)
CITED = re.compile(r"\b(?:CLM|TST|DEC|HND)-\d{3}\b")

LEVELS = ("0", "1", "2", "3", "4")
EMPTY = ("", *VALUES["missing"][0])  # nothing written, or "no data" in either language

# What `progress` reads of the programs that work after a handoff (Zavisha, Orshak, formerly Giermek).
LINKABLE = ("PROB", "GOAL", "EP", "US", "AC", "REQ", "NFR")
ARTIFACT_ID = re.compile(rf"(?:{'|'.join(LINKABLE)})-\d+")
ANY_SOURCE = re.compile(r"(?<![\w-])(?:S|INT)-\d+")
UPSTREAM = ("Problem", "Goal", "Stories", "Story", "Applies to")  # columns that name what a row follows from
ARTIFACT_STATUSES = ("draft", "approved")
RUN_STATUSES = ("new", "running", "done", "waiting", "failed", "paused")
CLOSED = ("private", "raw", "secrets")

DOCUMENTS = (".md", ".txt", ".docx", ".pdf", ".xlsx", ".pptx")
SKIPPED = (".git", "node_modules", ".venv", "venv", "dist", "build", "__pycache__", "worktrees", "raw", "secrets",
           ".claude", ".agents")


# Every text the script prints or writes, once: (English, Polish). Values of the files come from `vocabulary`.
MESSAGES: dict[str, tuple[str, str]] = {
    # commands
    "no-folder": ("There is no folder {root}.", "Nie ma folderu {root}."),
    "no-file": ("There is no file {name}.", "Nie ma pliku {name}."),
    "not-utf8": ("The file {name} is not saved in UTF-8.", "Plik {name} nie jest zapisany w UTF-8."),
    "exists": ("The file {path} already exists, I do not overwrite it.", "Plik {path} już istnieje, nie nadpisuję."),
    "no-numbers": ("No {prefix} numbers are left.", "Skończyły się numery {prefix}."),
    "need-name": ("Give --name made of small letters a-z, digits and hyphens.",
                  "Podaj --name złożone z małych liter a-z, cyfr i myślników."),
    "no-name": ("--name does not apply to the file {kind}.", "--name nie dotyczy pliku {kind}."),
    "other-language": ("The project's language is {have}, so --language {asked} is refused.",
                       "Język projektu to {have}, więc --language {asked} nie przejdzie."),
    "bad-today": ("--today must be a date YYYY-MM-DD.", "--today musi być datą RRRR-MM-DD."),
    # freeze and handoff
    "not-a-test": ("This is not a test file (format: 1, id: TST-NNN).",
                   "To nie jest plik testu (format: 1, id: TST-NNN)."),
    "already-frozen": ("The test is already frozen. A changed threshold is a new test with the field previous.",
                       "Test jest już zamrożony. Zmieniony próg to nowy test z polem previous."),
    "no-markers": ("There is no part between the markers herold:frozen:start and herold:frozen:end.",
                   "Brak części między znacznikami herold:frozen:start i herold:frozen:end."),
    "empty-fields": ("Empty fields: {fields}.", "Puste pola: {fields}."),
    "hypothesis-claim": ("Hypothesis must point to a claim CLM-NNN.", "Hipoteza musi wskazywać twierdzenie CLM-NNN."),
    "deadline-date": ("Deadline must be a date YYYY-MM-DD.", "Termin musi być datą RRRR-MM-DD."),
    "frozen": ("Frozen {id}: the threshold and the deadline are saved.", "Zamrożony {id}: próg i termin zapisane."),
    "not-a-handoff": ("This is not a handoff file (format: 1, id: HND-NNN).",
                      "To nie jest plik przekazania (format: 1, id: HND-NNN)."),
    "label-decision": ("Decision", "Decyzja"),
    "label-measure": ("Measure", "Miernik"),
    "label-check-date": ("Check date", "Data sprawdzenia"),
    # check
    "no-product": ("There is no product/ folder. Start with /herold:review.",
                   "Brak folderu product/. Zacznij od /herold:review."),
    "no-format": ("The file header has no `format: 1`.", "Brak `format: 1` w nagłówku pliku."),
    "no-table": ("There is no table with the marker {marker}.", "Brak tabeli ze znacznikiem {marker}."),
    "row-width": ("The row has {have} cells instead of {want}.", "Wiersz ma {have} komórek zamiast {want}."),
    "row-id": ("ID “{id}” is not of the form {prefix}-NNN.", "ID „{id}” nie ma postaci {prefix}-NNN."),
    "header-id": ("id “{id}” is not of the form {prefix}-NNN.", "id „{id}” nie ma postaci {prefix}-NNN."),
    "twice": ("{id} appears a second time (also {other}).", "{id} występuje drugi raz (także {other})."),
    "no-id": ("{id}, which is cited, does not exist.", "Wskazany {id} nie istnieje."),
    "no-id-no-file": ("{id}, which is cited, does not exist: there is no file product/{home}.",
                      "Wskazany {id} nie istnieje: brak pliku product/{home}."),
    "quoted": ("“{value}”", "„{value}”"),
    "nothing-written": ("empty", "puste"),
    "not-allowed": ("{name}: {value}; allowed: {allowed}.", "{name}: {value}; dozwolone: {allowed}."),
    "column-kind": ("Kind", "Rodzaj"),
    "column-state": ("State", "Stan"),
    "column-evidence": ("Evidence", "Dowód"),
    "column-decision": ("Decision", "Decyzja"),
    "column-novelty": ("Novelty", "Nowość"),
    "not-a-date": ("{name} is not a date YYYY-MM-DD.", "{name} nie jest datą RRRR-MM-DD."),
    "decision-date": ("Date is not of the form YYYY-MM-DD.", "Data nie ma postaci RRRR-MM-DD."),
    "level-not-here": ("Evidence (0-4) is written only for a hypothesis.",
                       "Dowód (0-4) wpisuje się tylko przy hipotezie."),
    "no-source": ("{cid}: {kind} without a source.", "{cid}: {kind} bez źródła."),
    "inference-source": ("{cid}: an inference must point to claims CLM-NNN.",
                         "{cid}: wniosek musi wskazywać twierdzenia CLM-NNN."),
    "claim-date": ("{cid}: no valid date in Checked or Valid until.",
                   "{cid}: brak poprawnej daty Sprawdzono lub Ważne do."),
    "claim-expired": ("{cid}: {since}.", "{cid}: {since}."),
    "not-rechecked": ("not checked at the last review", "nie sprawdzono przy ostatnim przeglądzie"),
    "valid-until": ("valid until {date}", "ważne do {date}"),
    "reason-expired": ("has expired", "stracił ważność"),
    "reason-state": ("has the state “{state}”", "ma stan „{state}”"),
    "inference-stale": ("{cid}: the inference rests on {cited}, which {reason}.",
                        "{cid}: wniosek opiera się na {cited}, który {reason}."),
    "no-owner": ("{did}: who decided is not written.", "{did}: nie wpisano, kto zdecydował."),
    "no-evidence": ("{did}: “build” needs a hypothesis that is not refuted, with evidence of at least {needed}, "
                    "or a reason in “Despite missing evidence, because”.",
                    "{did}: „robimy” wymaga nieobalonej hipotezy z dowodem co najmniej {needed} "
                    "albo powodu w „Mimo braku dowodu, bo”."),
    "unmeasurable": ("The outcome cannot be judged later, missing: {fields}.",
                     "Nie da się potem ocenić skutku, brakuje: {fields}."),
    "verdict": ("outcome should start with: {allowed}.", "outcome ma zaczynać się od: {allowed}."),
    "outcome-due": ("The outcome was to be checked on {date} and outcome is empty.",
                    "Skutek miał być sprawdzony {date}, a outcome jest pusty."),
    "unfinished-test": ("A finished test needs a result and must have been frozen before.",
                        "Zakończony test musi mieć result i być wcześniej zamrożony."),
    "changed": ("Hypothesis, threshold or deadline differ from the frozen ones. A change is a new test "
                "with the field previous.",
                "Hipoteza, próg lub termin różnią się od zamrożonych. Zmiana to nowy test z polem previous."),
    "test-overdue": ("The deadline of the test passed on {date}.", "Termin testu minął {date}."),
    "nothing": ("Nothing to report.", "Nic do zgłoszenia."),
    "not-yet": (" Not there yet: {files}.", " Jeszcze nie ma: {files}."),
    # inventory
    "head-folder": ("folder", "folder"),
    "head-documents": ("documents", "dokumenty"),
    "head-newest": ("newest change", "najnowsza zmiana"),
    "head-skipped": ("skipped folder", "pominięty folder"),
    "head-reason": ("reason", "powód"),
    "skip-access": ("no access", "brak dostępu"),
    "skip-rule": ("skipped by rule", "pomijany z zasady"),
    "skip-vendor": ("third-party libraries", "cudze biblioteki"),
    "skip-checkout": ("working copy or separate repository", "kopia robocza lub osobne repozytorium"),
    "skip-link": ("link", "dowiązanie"),
    # progress
    "no-handoffs": ("No handoffs in product/handoff/.", "Brak przekazań w product/handoff/."),
    "not-read": ("Not read: {files}.", "Nie odczytano: {files}."),
    "head-file": ("file", "plik"),
    "head-decision": ("decision", "decyzja"),
    "head-imported": ("imported", "zaimportowane"),
    "head-described": ("described", "opisane"),
    "head-built": ("built", "zbudowane"),
    "manifest-unread": ("unknown (sources/manifest.yml was not read)",
                        "nie wiadomo (nie odczytano sources/manifest.yml)"),
    "manifest-missing": ("unknown (no sources/manifest.yml)", "nie wiadomo (brak sources/manifest.yml)"),
    "imported-yes": ("yes: {ids} (sources/manifest.yml)", "tak: {ids} (sources/manifest.yml)"),
    "name-other-content": ("unknown ({ids} has the same name, other content)",
                           "nie wiadomo ({ids} ma tę samą nazwę, inną treść)"),
    "name-no-docx": ("unknown ({ids} has the same name, there is no .docx file to compare)",
                     "nie wiadomo ({ids} ma tę samą nazwę, a pliku .docx do porównania brak)"),
    "no-docx": ("unknown (no .docx file to compare)", "nie wiadomo (brak pliku .docx do porównania)"),
    "manifest-partly": ("unknown (sources/manifest.yml was only partly read)",
                        "nie wiadomo (sources/manifest.yml odczytany tylko częściowo)"),
    "imported-no": ("no (not in sources/manifest.yml)", "nie (brak w sources/manifest.yml)"),
    "status-draft": ("draft", "szkic"),
    "status-approved": ("approved", "zatwierdzone"),
    "status-unknown": ("unknown status", "status nieznany"),
    "no-import": ("unknown (no confirmed import)", "nie wiadomo (brak potwierdzonego importu)"),
    "knowledge-unread": ("unknown (not everything in knowledge/ could be read)",
                         "nie wiadomo (nie wszystko w knowledge/ dało się odczytać)"),
    "cited-elsewhere": ("unknown (knowledge/ mentions {ids}, but not in a row of a problem, goal or requirement)",
                        "nie wiadomo (knowledge/ wymienia {ids}, ale nie w wierszu problemu, celu ani wymagania)"),
    "described-no": ("no (nothing in knowledge/ cites {ids})", "nie (nic w knowledge/ nie cytuje {ids})"),
    "run-unknown": ("unknown", "nieznany"),
    "run-state": ("{name}, status {status}", "{name}, stan {status}"),
    "built-yes": ("yes: {ids} (run {names}, on a branch; merged: unknown)",
                  "tak: {ids} (przebieg {names}, na gałęzi; scalenie: nie wiadomo)"),
    "built-unproven": ("no proof in tests: {ids}", "bez dowodu w testach: {ids}"),
    "built-unfinished": ("unfinished: {ids} (run {names})", "nieukończone: {ids} (przebieg {names})"),
    "built-unknown": ("unknown (no run record points to this handoff)",
                      "nie wiadomo (żaden zapis przebiegu nie wskazuje tego przekazania)"),
    "past": ("{date} (past)", "{date} (minął)"),
    "no-verdict": ("entered without a verdict", "wpisany bez werdyktu"),
}


def say(key: str, language: str, **values: object) -> str:
    return MESSAGES[key][LANGUAGES.index(language)].format(**values)


class Problem(Exception):
    """A message that is put into words once the language is known."""

    def __init__(self, key: str, **values: object) -> None:
        super().__init__(key)
        self.key, self.values = key, values

    def text(self, language: str) -> str:
        return say(self.key, language, **self.values)


class Refused(Problem):
    """The command cannot do what was asked (exit 1)."""


class Usage(Problem):
    """Wrong usage (exit 2)."""


# ---------------------------------------------------------------- parsing

def _normalise(text: str) -> str:
    return text.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Flat `key: value` frontmatter and the rest of the file."""
    text = _normalise(text)
    match = re.match(r"---[ \t]*\n(.*?)^---[ \t]*(?:\n|\Z)", text, re.DOTALL | re.MULTILINE)
    if not match:
        return {}, text
    meta = {}
    for line in match.group(1).split("\n"):
        key, colon, value = line.partition(":")
        if colon:
            meta[key.strip()] = value.strip()
    return meta, text[match.end():]


def split_row(line: str) -> list[str]:
    """Cells of one table line; `\\|` is a pipe inside a cell."""
    line = line.strip().removeprefix("|")
    if line.endswith("|") and not line.endswith("\\|"):
        line = line[:-1]
    return [cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", line)]


def _is_separator(line: str) -> bool:
    return bool(re.fullmatch(r"\s*\|?[\s:|-]*-[\s:|-]*", line))


def _table(text: str, marker: str) -> list[tuple[int, list[str]]] | None:
    """Data rows with their line numbers, or None when the marker is missing."""
    lines = _normalise(text).split("\n")
    start = next((i for i, line in enumerate(lines) if line.strip() == marker), None)
    if start is None:
        return None
    filled = [(i + 1, lines[i]) for i in range(start + 1, len(lines)) if lines[i].strip()]
    rows = []
    for index, (number, line) in enumerate(filled):
        if not line.lstrip().startswith("|"):
            break
        if index < 2:  # header and separator
            continue
        if index + 1 < len(filled) and _is_separator(filled[index + 1][1]):  # header of another table
            break
        cells = split_row(line)
        if not cells[0].endswith("NNN"):
            rows.append((number, cells))
    return rows


def read_table(text: str, marker: str) -> list[list[str]]:
    return [cells for _, cells in _table(text, marker) or []]


def fingerprint(text: str) -> str:
    """SHA-256 of a frozen part; line ends, BOM, trailing spaces and outer blank lines do not count."""
    lines = [line.rstrip() for line in _normalise(text).split("\n")]
    return hashlib.sha256("\n".join(lines).strip("\n").encode("utf-8")).hexdigest()


def _value(cell: str | None) -> str:
    cell = (cell or "").strip()
    return "" if cell == "-" else cell


def _date(cell: str | None) -> date | None:
    cell = _value(cell)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", cell):
        return None
    try:
        return date.fromisoformat(cell)
    except ValueError:
        return None


def _frozen_lines(part: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for line in _normalise(part).split("\n"):
        key, colon, value = line.partition(":")
        if colon:
            found.setdefault(canonical("frozen_line", key.strip()) or key.strip(), _value(value))
    return found


# ---------------------------------------------------------------- files

def _read(path: Path) -> str:
    try:
        return path.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        raise Refused("not-utf8", name=path.name) from None


def _create(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(path, "xb") as file:
            file.write(data)
    except FileExistsError:
        raise Refused("exists", path=path) from None


def _existing(root: Path, name: str) -> Path:
    for path in (root / name, Path(name)):
        if path.is_file():
            return path
    raise Usage("no-file", name=name)


def _product_files(product: Path) -> list[Path]:
    """Herold's Markdown files; private notes, trial kits and hidden folders are never read."""
    return sorted(
        path for path in product.rglob("*.md")
        if path.is_file() and path.relative_to(product).parts[0] not in ("private", "trial")
        and not any(part.startswith(".") for part in path.relative_to(product).parts)
    )


# ---------------------------------------------------------------- language

def _headings(text: str) -> list[str]:
    body = re.sub(r"<!--.*?-->", "", parse_frontmatter(text)[1], flags=re.DOTALL)
    return [line.rstrip() for line in body.split("\n") if line.startswith("#")]


def _own_headings() -> dict[str, set[str]]:
    """Headings of the templates that belong to one language only."""
    found = {
        language: {line for path in (TEMPLATES / language).glob("*.md")
                   for line in _headings(path.read_text(encoding="utf-8"))}
        for language in LANGUAGES
    }
    return {language: found[language] - set().union(*(found[other] for other in LANGUAGES if other != language))
            for language in LANGUAGES}


def _any_text(path: Path) -> str:
    try:
        return path.read_bytes().decode("utf-8", "replace")
    except OSError:
        return ""


def known_language(root: Path) -> str | None:
    """The language the project already has, None when no Herold file tells."""
    product = root / "product"
    state = product / "state.md"
    if state.is_file():  # a project from before the field `language` is Polish
        value = parse_frontmatter(_any_text(state))[0].get("language", "")
        return value if value in LANGUAGES else "pl"
    own = _own_headings()
    # Only where Herold itself writes: nothing deeper, so never a `raw/` or `secrets/` folder.
    paths = [product / f"{kind}.md" for kind in SINGLE]
    for folder, _ in NAMED.values():
        paths += sorted((product / folder).glob("*.md"))
    for path in paths:
        if path.is_file() and _inside(root, path):
            for line in _headings(_any_text(path)):
                for language in LANGUAGES:
                    if line in own[language]:
                        return language
    return None


def project_language(root: Path) -> str:
    return known_language(root) or "en"


# ---------------------------------------------------------------- new

def _next_id(product: Path, prefix: str) -> str:
    used = [0]
    for path in _product_files(product):
        used += map(int, re.findall(rf"\b{prefix}-(\d{{3}})\b", path.read_bytes().decode("utf-8", "replace")))
    if max(used) >= 999:
        raise Refused("no-numbers", prefix=prefix)
    return f"{prefix}-{max(used) + 1:03d}"


def cmd_new(root: Path, kind: str, name: str | None, asked: str | None) -> int:
    have = known_language(root)
    if asked and have and asked != have:
        raise Refused("other-language", have=have, asked=asked)
    product = root / "product"
    today = date.today().isoformat()
    template = _normalise(_read(TEMPLATES / (have or asked or "en") / f"{kind}.md"))
    if kind in NAMED:
        if name is None or not re.fullmatch(r"[a-z0-9-]+", name):
            raise Usage("need-name")
        folder, prefix = NAMED[kind]
        path = product / folder / f"{today}-{name}.md"
        text = template.replace(f"{prefix}-NNN", _next_id(product, prefix), 1)
    else:
        if name is not None:
            raise Usage("no-name", kind=kind)
        path = product / f"{kind}.md"
        text = re.sub(r"(?m)^updated:[ \t]*$", f"updated: {today}", template, count=1)
    ignore = product / "private" / ".gitignore"
    if not ignore.exists():
        _create(ignore, b"*\n")
    _create(path, text.encode("utf-8"))
    print(path.relative_to(root).as_posix())
    return 0


# ---------------------------------------------------------------- freeze

def _set_fields(text: str, fields: dict[str, str]) -> str:
    """Rewrite frontmatter lines, keeping the BOM and line ends of the file."""
    lines = text.splitlines(keepends=True)
    end = next(i for i in range(1, len(lines)) if lines[i].rstrip() == "---")
    newline = "\r\n" if lines[0].endswith("\r\n") else "\n"
    for key, value in fields.items():
        line = f"{key}: {value}"
        for i in range(1, end):
            if lines[i].partition(":")[0].strip() == key:
                lines[i] = line + lines[i][len(lines[i].rstrip("\r\n")):]
                break
        else:
            lines.insert(end, line + newline)
            end += 1
    return "".join(lines)


def cmd_freeze(root: Path, name: str) -> int:
    language = project_language(root)
    path = _existing(root, name)
    text = _read(path)
    meta, body = parse_frontmatter(text)
    if meta.get("format") != "1" or not meta.get("id", "").startswith("TST-"):
        raise Refused("not-a-test")
    if (canonical("test_status", meta.get("status", "")) != "draft" or _value(meta.get("fingerprint"))
            or _value(meta.get("frozen"))):
        raise Refused("already-frozen")
    part = FROZEN.search(body)
    if not part:
        raise Refused("no-markers")
    lines = _frozen_lines(part.group(1))
    missing = [shown("frozen_line", key, language) for key, _ in VALUES["frozen_line"] if lines.get(key, "") in EMPTY]
    if missing:
        raise Refused("empty-fields", fields=", ".join(missing))
    if not re.search(r"\bCLM-\d{3}\b", lines["Hypothesis"]):
        raise Refused("hypothesis-claim")
    if _date(lines["Deadline"]) is None:
        raise Refused("deadline-date")
    fields = {"status": shown("test_status", "frozen", language), "frozen": date.today().isoformat(),
              "fingerprint": fingerprint(part.group(1))}
    path.write_bytes(_set_fields(text, fields).encode("utf-8"))
    print(say("frozen", language, id=meta["id"]))
    return 0


# ---------------------------------------------------------------- check

class Report:
    def __init__(self, language: str) -> None:
        self.language = language
        self.rows: list[tuple[str, str, str, str]] = []

    def say(self, key: str, **values: object) -> str:
        return say(key, self.language, **values)

    def error(self, check: str, message: str, location: str) -> None:
        self.rows.append((check, "error", message, location))

    def warning(self, check: str, message: str, location: str) -> None:
        self.rows.append((check, "warning", message, location))

    def one_of(self, name: str, value: str, values: list[str] | tuple[str, ...], location: str) -> None:
        written = self.say("quoted", value=value) if value else self.say("nothing-written")
        self.error("herold.value", self.say("not-allowed", name=name, value=written, allowed=", ".join(values)),
                   location)

    def words(self, field: str) -> list[str]:
        return [shown(field, english, self.language) for english, _ in VALUES[field]]

    def allowed(self, name: str, value: str, field: str, location: str) -> None:
        if canonical(field, value) is None:
            self.one_of(name, value, self.words(field), location)


def _rows(report: Report, text: str, marker: str, width: int, prefix: str, where: str) -> list[tuple[str, list[str]]]:
    """Table rows of the right width; a wrong width or ID is reported."""
    table = _table(text, marker)
    if table is None:
        report.error("herold.format", report.say("no-table", marker=marker), where)
        return []
    good = []
    for number, cells in table:
        location = f"{where}:{number}"
        if len(cells) != width:
            report.error("herold.format", report.say("row-width", have=len(cells), want=width), location)
        elif not re.fullmatch(rf"{prefix}-\d{{3}}", cells[0]):
            report.error("herold.value", report.say("row-id", id=cells[0], prefix=prefix), location)
        else:
            good.append((location, cells))
    return good


def run_checks(root: Path, today: date) -> list[tuple[str, str, str, str]]:
    product = root / "product"
    language = project_language(root)
    if not product.is_dir():
        return [("herold.format", "warning", say("no-product", language), "product/")]
    report = Report(language)
    files: dict[str, tuple[dict[str, str], str, str]] = {}  # path in product/ -> meta, body, whole text
    for path in _product_files(product):
        name = path.relative_to(product).as_posix()
        where = f"product/{name}"
        try:
            text = _read(path)
        except (Refused, OSError) as problem:
            text_of = problem.text(language) if isinstance(problem, Problem) else str(problem)
            report.error("herold.format", text_of, where)
            continue
        meta, body = parse_frontmatter(text)
        if meta.get("format") != "1":
            report.error("herold.format", report.say("no-format"), where)
        files[name] = (meta, body, text)

    defined: dict[str, str] = {}  # ID -> where it was defined

    def define(identifier: str, location: str) -> None:
        if identifier in defined:
            report.error("herold.id", report.say("twice", id=identifier, other=defined[identifier]), location)
        else:
            defined[identifier] = location

    claims = []
    if "claims.md" in files:
        claims = _rows(report, files["claims.md"][2], CLAIMS_MARKER, 8, "CLM", "product/claims.md")
    decisions = []
    if "decisions.md" in files:
        decisions = _rows(report, files["decisions.md"][2], DECISIONS_MARKER, 8, "DEC", "product/decisions.md")
    for location, cells in claims + decisions:
        define(cells[0], location)
    # A row that could not be read still owns its ID; reporting it as missing would only add noise.
    for name, marker in (("claims.md", CLAIMS_MARKER), ("decisions.md", DECISIONS_MARKER)):
        for cells in read_table(files[name][2], marker) if name in files else []:
            defined.setdefault(cells[0], f"product/{name}")

    for name, (meta, _, _) in files.items():
        for folder, prefix in NAMED.values():
            if name.startswith(f"{folder}/"):
                identifier = meta.get("id", "")
                if re.fullmatch(rf"{prefix}-\d{{3}}", identifier):
                    define(identifier, f"product/{name}")
                else:
                    report.error("herold.value", report.say("header-id", id=identifier, prefix=prefix), f"product/{name}")

    for name, (_, _, text) in files.items():
        for identifier in sorted(set(CITED.findall(text))):
            if identifier not in defined:
                message = report.say("no-id", id=identifier)
                home = {"CLM": "claims.md", "DEC": "decisions.md"}.get(identifier[:3])
                if home and home not in files:
                    message = report.say("no-id-no-file", id=identifier, home=home)
                report.error("herold.id", message, f"product/{name}")

    state = files.get("state.md", ({},))[0]
    reviewed = _date(state.get("reviewed"))
    if "state.md" in files:
        if _value(state.get("language")) and state["language"] not in LANGUAGES:
            report.one_of("language", state["language"], LANGUAGES, "product/state.md")
        if _value(state.get("stage")):
            report.allowed("stage", state["stage"], "stage", "product/state.md")
        if _value(state.get("reviewed")) and reviewed is None:
            report.error("herold.value", report.say("not-a-date", name="reviewed"), "product/state.md")

    unsettled: dict[str, str] = {}  # CLM -> why an inference from it needs checking
    hypotheses: dict[str, int] = {}  # CLM of a hypothesis -> evidence level
    for location, (cid, _, kind, source, checked, valid, level, status) in claims:
        kind, source, valid, level, status = (_value(x) for x in (kind, source, valid, level, status))
        report.allowed(report.say("column-kind"), kind, "kind", location)
        report.allowed(report.say("column-state"), status, "state", location)
        sort, holds = canonical("kind", kind), canonical("state", status)
        if sort == "hypothesis":
            if level not in LEVELS:
                report.one_of(report.say("column-evidence"), level, LEVELS, location)
            elif holds != "refuted":
                hypotheses[cid] = int(level)
        elif level:
            report.error("herold.value", report.say("level-not-here"), location)

        if sort in ("fact", "statement", "inference") and not source:
            report.error("herold.claim-source",
                         report.say("no-source", cid=cid, kind=shown("kind", sort, language)), location)
        elif sort == "inference" and not re.search(r"\bCLM-\d{3}\b", source):
            report.error("herold.claim-source", report.say("inference-source", cid=cid), location)

        seen, until = _date(checked), _date(valid)
        at_review = canonical("valid_until", valid) == "review"
        if sort in ("fact", "statement") and (seen is None or (until is None and not at_review)):
            report.error("herold.claim-date", report.say("claim-date", cid=cid), location)
        expired = until is not None and until < today
        if at_review:
            expired = seen is not None and reviewed is not None and seen < reviewed
        if expired:
            since = report.say("not-rechecked") if at_review else report.say("valid-until", date=until)
            report.warning("herold.claim-expired", report.say("claim-expired", cid=cid, since=since), location)
            unsettled[cid] = report.say("reason-expired")
        if holds in ("refuted", "to recheck"):
            unsettled[cid] = report.say("reason-state", state=shown("state", holds, language))

    for location, cells in claims:
        if canonical("kind", _value(cells[2])) == "inference":
            for cited in re.findall(r"\bCLM-\d{3}\b", cells[3]):
                if cited in unsettled:
                    message = report.say("inference-stale", cid=cells[0], cited=cited, reason=unsettled[cited])
                    report.warning("herold.inference-stale", message, location)

    for location, (did, when, what, _, novelty, evidence, reason, who) in decisions:
        what, novelty = _value(what), _value(novelty)
        report.allowed(report.say("column-decision"), what, "decision", location)
        report.allowed(report.say("column-novelty"), novelty, "novelty", location)
        if _value(when) and _date(when) is None:
            report.error("herold.value", report.say("decision-date"), location)
        if _value(who) in EMPTY:
            report.error("herold.decision-owner", report.say("no-owner", did=did), location)
        if canonical("decision", what) == "build" and _value(reason) in EMPTY:
            needed = 2 if canonical("novelty", novelty) == "feature" else 3
            if not any(hypotheses.get(cid, -1) >= needed for cid in re.findall(r"\bCLM-\d{3}\b", evidence)):
                report.error("herold.decision-evidence", report.say("no-evidence", did=did, needed=needed), location)

    for name, (meta, body, _) in files.items():
        where = f"product/{name}"
        if name.startswith("tests/"):
            _check_test(report, meta, body, today, where)
        if name.startswith("handoff/"):
            check_on = _date(meta.get("check_on"))
            absent = [key for key in ("measure", "check_on") if _value(meta.get(key)) in EMPTY]
            if absent and _value(meta.get("decision")):
                report.warning("herold.outcome-unmeasurable",
                               report.say("unmeasurable", fields=", ".join(absent)), where)
            outcome = _value(meta.get("outcome"))
            if outcome and canonical("outcome", outcome.split()[0].strip(",:;.")) is None:
                report.warning("herold.outcome-verdict",
                               report.say("verdict", allowed=", ".join(report.words("outcome"))), where)
            if _value(meta.get("check_on")) and check_on is None:
                report.error("herold.value", report.say("not-a-date", name="check_on"), where)
            elif check_on and check_on < today and not outcome:
                report.warning("herold.outcome-due", report.say("outcome-due", date=check_on), where)

    if not report.rows:
        absent = [f"{kind}.md" for kind in SINGLE if f"{kind}.md" not in files]
        message = report.say("nothing") + (report.say("not-yet", files=", ".join(absent)) if absent else "")
        return [("herold", "ok", message, "product/")]
    return report.rows


def _check_test(report: Report, meta: dict[str, str], body: str, today: date, where: str) -> None:
    status, result = _value(meta.get("status")), _value(meta.get("result"))
    frozen, stored = _value(meta.get("frozen")), _value(meta.get("fingerprint"))
    report.allowed("status", status, "test_status", where)
    if result:
        report.allowed("result", result, "result", where)
    if frozen and _date(frozen) is None:
        report.error("herold.value", report.say("not-a-date", name="frozen"), where)
    part = FROZEN.search(body)
    stands = canonical("test_status", status)
    if stands == "finished" and (not result or not frozen or not stored):
        report.error("herold.test-result", report.say("unfinished-test"), where)
        if not stored:
            return
    if stored or stands == "frozen":
        if not part or fingerprint(part.group(1)) != stored:
            report.error("herold.threshold-changed", report.say("changed"), where)
    if stands == "frozen" and part:
        due = _date(_frozen_lines(part.group(1)).get("Deadline"))
        if due and due < today:
            report.warning("herold.test-overdue", report.say("test-overdue", date=due), where)


def _cell(value: str) -> str:
    return value.replace("\n", " ").replace("|", "\\|")


def _print_table(header: tuple[str, ...], rows: list[tuple[str, ...]]) -> None:
    print("| " + " | ".join(header) + " |")
    print("|" + "---|" * len(header))
    for row in rows:
        print("| " + " | ".join(_cell(str(value)) for value in row) + " |")


def _print_version() -> None:
    """The release that ran, so that a problem found later can be tied to it."""
    try:
        print(f"\nHerold {json.loads(MANIFEST.read_text(encoding='utf-8'))['version']}")
    except (OSError, ValueError, KeyError, TypeError):
        pass


def cmd_check(root: Path, today: str | None) -> int:
    day = date.today() if today is None else _date(today)
    if day is None:
        raise Usage("bad-today")
    rows = run_checks(root, day)
    _print_table(("check", "status", "message", "location"), rows)
    _print_version()
    return 1 if any(row[1] == "error" for row in rows) else 0


# ---------------------------------------------------------------- inventory

def cmd_inventory(root: Path) -> int:
    language = project_language(root)
    found: list[tuple[str, int, str]] = []
    skipped: list[tuple[str, str]] = []
    top = os.path.realpath(root)

    def name_of(path: str) -> str:
        return Path(os.path.relpath(path, top)).as_posix()

    def unreadable(problem: OSError) -> None:
        skipped.append((name_of(problem.filename), say("skip-access", language)))

    def is_link(folder: str, name: str) -> bool:
        # Also true for Windows junctions, which os.walk would follow.
        path = os.path.join(folder, name)
        return os.path.normcase(os.path.realpath(path)) != os.path.normcase(path)

    for folder, folders, files in os.walk(top, onerror=unreadable):
        kept = []
        for name in sorted(folders, key=str.casefold):
            path = os.path.join(folder, name)
            if name.casefold() in SKIPPED or (folder == top and name.casefold() == "product"):
                skipped.append((name_of(path), say("skip-rule", language)))
            elif name == "vendor" and any(os.path.isfile(os.path.join(path, f)) for f in ("autoload.php", "modules.txt")):
                skipped.append((name_of(path), say("skip-vendor", language)))
            elif os.path.exists(os.path.join(path, ".git")):
                skipped.append((name_of(path), say("skip-checkout", language)))
            elif is_link(folder, name):
                skipped.append((name_of(path), say("skip-link", language)))
            else:
                kept.append(name)
        folders[:] = kept
        times = []
        for name in files:
            if name.lower().endswith(DOCUMENTS) and not name.startswith("~$") and not is_link(folder, name):
                try:
                    times.append(os.stat(os.path.join(folder, name)).st_mtime)
                except OSError:
                    continue
        if times:
            found.append((name_of(folder), len(times), datetime.fromtimestamp(max(times)).date().isoformat()))

    head = (say("head-folder", language), say("head-documents", language), say("head-newest", language))
    _print_table(head, found)
    if skipped:
        print()
        _print_table((say("head-skipped", language), say("head-reason", language)), skipped)
    _print_version()
    return 0


# ---------------------------------------------------------------- handoff

def _paragraphs(body: str) -> list[tuple[str, str]]:
    """Markdown as (style, text) pairs; only what a handoff uses."""
    out: list[list[str]] = []
    open_block = False  # may the next plain line continue the last paragraph?
    fenced = False

    def add(text: str, style: str = "", continues: bool = False) -> None:
        nonlocal open_block
        out.append([style, text])
        open_block = continues

    for line in re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL).split("\n"):
        stripped = line.strip()
        if stripped.startswith("```"):
            fenced, open_block = not fenced, False
        elif fenced:
            add(line)
        elif not stripped:
            open_block = False
        elif heading := re.match(r"(#{1,6})\s+(.*)", stripped):
            add(heading.group(2), f"Heading{min(len(heading.group(1)), 3)}")
        elif stripped.startswith("|"):
            if not _is_separator(stripped):
                add(" | ".join(split_row(stripped)))
            open_block = False
        elif item := re.match(r"[-*+]\s+(.*)", stripped):
            add(f"- {item.group(1)}", continues=True)
        elif re.match(r"\d+[.)]\s", stripped):
            add(stripped, continues=True)
        elif stripped.startswith(">"):
            add(stripped.lstrip("> "))
        elif open_block:
            out[-1][1] += " " + stripped
        else:
            add(stripped, continues=True)
    return [(style, re.sub(r"\*\*(.+?)\*\*", r"\1", text)) for style, text in out]


_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
_OFFICE_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
_NOT_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def _docx(paragraphs: list[tuple[str, str]]) -> bytes:
    body = []
    for style, text in paragraphs:
        properties = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
        text = escape(_NOT_XML.sub("", text).replace("\t", " "))
        body.append(f'<w:p>{properties}<w:r><w:t xml:space="preserve">{text}</w:t></w:r></w:p>')
    headings = "".join(
        f'<w:style w:type="paragraph" w:styleId="Heading{level}"><w:name w:val="heading {level}"/>'
        f'<w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>'
        f'<w:pPr><w:keepNext/><w:spacing w:before="240" w:after="120"/><w:outlineLvl w:val="{level - 1}"/></w:pPr>'
        f'<w:rPr><w:b/><w:sz w:val="{size}"/></w:rPr></w:style>'
        for level, size in ((1, 32), (2, 28), (3, 24))
    )
    parts = {
        "[Content_Types].xml":
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" ContentType='
            '"application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '<Override PartName="/word/styles.xml" ContentType='
            '"application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
            "</Types>",
        "_rels/.rels":
            f'<Relationships xmlns="{_REL}"><Relationship Id="rId1" Type="{_OFFICE_REL}/officeDocument" '
            'Target="word/document.xml"/></Relationships>',
        "word/_rels/document.xml.rels":
            f'<Relationships xmlns="{_REL}"><Relationship Id="rId1" Type="{_OFFICE_REL}/styles" '
            'Target="styles.xml"/></Relationships>',
        "word/styles.xml":
            f'<w:styles xmlns:w="{_W}"><w:style w:type="paragraph" w:default="1" w:styleId="Normal">'
            f'<w:name w:val="Normal"/><w:qFormat/></w:style>{headings}</w:styles>',
        "word/document.xml":
            f'<w:document xmlns:w="{_W}"><w:body>{"".join(body)}</w:body></w:document>',
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, xml in parts.items():
            archive.writestr(name, _XML + xml)
    return buffer.getvalue()


def cmd_handoff(root: Path, name: str) -> int:
    language = project_language(root)
    path = _existing(root, name)
    meta, body = parse_frontmatter(_read(path))
    if meta.get("format") != "1" or not meta.get("id", "").startswith("HND-"):
        raise Refused("not-a-handoff")
    opening = []
    for key, label in (("decision", "label-decision"), ("measure", "label-measure"), ("check_on", "label-check-date")):
        value = _value(meta.get(key))
        if value in EMPTY:
            value = shown("missing", "no data", language)
        opening.append(("", f"{say(label, language)}: {value}"))
    target = path.with_suffix(".docx")
    _create(target, _docx(opening + _paragraphs(body)))
    print(target)
    return 0


# ---------------------------------------------------------------- progress
# Read only. A link is stated only where a file records it; everything else is unknown.

def _text(path: Path) -> str | None:
    try:
        return path.read_bytes().decode("utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return None


def _inside(root: Path, path: Path) -> bool:
    """A file of this project, outside the folders nobody may read, also when reached through a link."""
    try:
        parts = path.resolve().relative_to(root.resolve()).parts
    except (OSError, ValueError):
        return False
    return not any(part.casefold() in CLOSED for part in parts)


def _manifest(root: Path, unread: list[str]) -> tuple[list[dict[str, str]] | None, bool]:
    """Zavisha's source list (None: there is none or it cannot be understood) and whether all of it was read."""
    path = root / "sources" / "manifest.yml"
    if not path.is_file():
        return None, False
    text = _text(path) if _inside(root, path) else None
    entries: list[dict[str, str]] = []
    current: dict[str, str] | None = None  # the entry whose fields are being read
    whole = True
    for line in (text or "").splitlines():
        if start := re.match(r"\s*-\s+id:\s*['\"]?(S-\d+)['\"]?\s*$", line):
            current = {"id": start.group(1)}
            entries.append(current)
        elif re.match(r"\s*-\s*(?:\{|(?:id|original_name|sha256|kind|date|privacy_level|files):)", line):
            current, whole = None, False  # an entry written another way could be the one that is looked for
        elif current is not None and (field := re.match(r"\s+(original_name|sha256):\s*(.*)", line)):
            current[field.group(1)] = field.group(2).strip().strip("'\"")
    if not entries and not re.search(r"(?m)^sources:\s*\[\]\s*$", text or ""):
        unread.append("sources/manifest.yml")
        return None, False
    return entries, whole and all(e.get("sha256") for e in entries)  # no hash: the entry may be cut off


def _imported(root: Path, handoff: Path, entries: list[dict[str, str]] | None, whole: bool,
              language: str) -> tuple[str, list[str]]:
    """The cell and the source ids that are proven to be this handoff."""
    if entries is None:
        there = (root / "sources" / "manifest.yml").is_file()
        return say("manifest-unread" if there else "manifest-missing", language), []
    docx = handoff.with_suffix(".docx")
    try:
        digest = hashlib.sha256(docx.read_bytes()).hexdigest()
    except OSError:
        digest = None
    found = [e["id"] for e in entries if digest and e.get("sha256") == digest]
    if found:
        return say("imported-yes", language, ids=", ".join(found)), found
    named = [e["id"] for e in entries if e.get("original_name") == docx.name]
    if named:
        return say("name-other-content" if digest else "name-no-docx", language, ids=", ".join(named)), []
    if digest is None:
        return say("no-docx", language), []
    if not whole:
        return say("manifest-partly", language), []
    return say("imported-no", language), []


def _knowledge(root: Path, unread: list[str]) -> tuple[list[tuple[str, str, dict[str, str], str]], str]:
    """Every table row of knowledge/ that has an artifact ID (ID, file status, cells by column, whole row),
    and the whole text of knowledge/ without comments."""
    rows, texts = [], []
    for path in sorted((root / "knowledge").rglob("*.md")):
        if not path.is_file() or not _inside(root, path):
            continue
        text = _text(path)
        if text is None:
            unread.append(path.relative_to(root).as_posix())
            continue
        visible = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
        texts.append("\n".join(line for line in visible.split("\n") if "-NNN" not in line))  # not template rows
        meta, body = parse_frontmatter(text)
        status = meta.get("status", "")
        status = status if status in ARTIFACT_STATUSES else "unknown"
        header: list[str] = []
        for line in re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL).split("\n"):
            if not line.lstrip().startswith("|"):
                header = []
            elif not header:
                header = split_row(line)
            elif not _is_separator(line):
                cells = split_row(line)
                if ARTIFACT_ID.fullmatch(cells[0]):
                    rows.append((cells[0], status, dict(zip(header[1:], cells[1:])), " ".join(cells[1:])))
    return rows, "\n".join(texts)


def _cites(sources: list[str]) -> re.Pattern[str]:
    return re.compile(rf"(?<![\w-])(?:{'|'.join(sources)})(?!\d)")


def _upstream(cells: dict[str, str]) -> set[str]:
    return set(ARTIFACT_ID.findall(" ".join(cells.get(name, "") for name in UPSTREAM)))


def _described(rows: list[tuple[str, str, dict[str, str], str]], sources: list[str]) -> dict[str, str]:
    """ID -> status of every row that cites one of the sources, or follows from such a row."""
    cites = _cites(sources)
    linked = {rid for rid, _, _, whole in rows if cites.search(whole)}
    problems: dict[str, set[str]] = {}  # goal -> the problems it is about
    for rid, _, cells, _ in rows:
        if rid.startswith("GOAL-"):
            problems.setdefault(rid, set()).update(re.findall(r"\bPROB-\d+\b", cells.get("Problem", "")))
    while True:
        # A goal may cite the source for one number only; it passes the link on when its problems are linked too.
        passing = {rid for rid in linked
                   if not rid.startswith("GOAL-") or (problems.get(rid) and problems[rid] <= linked)}
        more = {
            rid for rid, _, cells, whole in rows
            if rid not in linked and not rid.startswith("PROB-")  # there `Problem` is the description itself
            and not ANY_SOURCE.search(whole)  # a row with another source of its own comes from there
            and passing & _upstream(cells)
        }
        if not more:
            break
        linked |= more
    found: dict[str, str] = {}
    for rid, status, _, _ in rows:
        if rid in linked and found.get(rid) != "approved":
            found[rid] = status
    order = lambda rid: (LINKABLE.index(rid.split("-")[0]), int(rid.split("-")[1]))
    return {rid: found[rid] for rid in sorted(found, key=order)}


def _proven(task: dict, record: object) -> bool:
    """Orshak's own rule for a done task that a test does prove."""
    if not isinstance(record, dict) or record.get("status") != "done":
        return False
    tests = record.get("criteria")
    return bool(task.get("check") and not task.get("no_test") and record.get("red") not in ("no", "not asked")
                and all(tests.values() if isinstance(tests, dict) else []))


def _runs(root: Path, unread: list[str]) -> list[tuple[str, str, list[str], set[str]]]:
    """Orshak runs, also under its former name Giermek: folder name, state, the IDs its tasks name as criteria,
    and those a test proves."""
    runs = []
    found = [path for folder in (".orshak", ".giermek") for path in (root / folder / "runs").glob("*/state.json")]
    for path in sorted(found, key=lambda path: path.parent.name):
        try:
            state = json.loads(_text(path) or "")
            tasks = [task for task in state["plan"] if isinstance(task, dict)]
            records = state.get("tasks") if isinstance(state.get("tasks"), dict) else {}
            named = [(c, _proven(task, records.get(str(task.get("id")))))
                     for task in tasks if isinstance(task.get("criteria"), list)
                     for c in task["criteria"] if isinstance(c, str)]
            status = state["status"] if state["status"] in RUN_STATUSES else "unknown"
        except (ValueError, KeyError, TypeError):
            unread.append(path.relative_to(root).as_posix())
            continue
        runs.append((path.parent.name, status, [c for c, _ in named], {c for c, proven in named if proven}))
    return runs


def _built(runs: list[tuple[str, str, list[str], set[str]]], linked: list[str], language: str) -> str:
    done: dict[str, list[str]] = {}  # ID -> runs that finished it
    open_: dict[str, list[str]] = {}
    proven: set[str] = set()
    for name, status, criteria, tested in runs:
        if status == "done":
            proven |= tested
        for rid in set(criteria) & set(linked):
            if status == "done":
                done.setdefault(rid, []).append(name)
            else:
                word = say("run-unknown", language) if status == "unknown" else status
                open_.setdefault(rid, []).append(say("run-state", language, name=name, status=word))

    def named(found: dict[str, list[str]]) -> dict[str, str]:
        ids = [rid for rid in linked if rid in found]
        return {"ids": ", ".join(ids), "names": ", ".join(sorted({run for rid in ids for run in found[rid]}))}

    parts = []
    if done:
        parts.append(say("built-yes", language, **named(done)))
        if unproven := [rid for rid in linked if rid in done and rid not in proven]:
            parts.append(say("built-unproven", language, ids=", ".join(unproven)))
    if rest := {rid: names for rid, names in open_.items() if rid not in done}:
        parts.append(say("built-unfinished", language, **named(rest)))
    return "; ".join(parts) or say("built-unknown", language)


STATUS_WORDS = {"draft": "status-draft", "approved": "status-approved", "unknown": "status-unknown"}


def cmd_progress(root: Path, today: str | None) -> int:
    day = date.today() if today is None else _date(today)
    if day is None:
        raise Usage("bad-today")
    language = project_language(root)
    unknown, no_data = shown("missing", "unknown", language), shown("missing", "no data", language)
    handoffs = sorted((root / "product" / "handoff").glob("*.md"))
    if not handoffs:
        print(say("no-handoffs", language))
        _print_version()
        return 0

    unread: list[str] = []
    entries, whole = _manifest(root, unread)
    knowledge, words = _knowledge(root, unread)
    knowledge_unread = any(name.startswith("knowledge/") for name in unread)
    runs = _runs(root, unread)
    decided = {cells[0]: cells[2] for cells in
               read_table(_text(root / "product" / "decisions.md") or "", DECISIONS_MARKER) if len(cells) == 8}

    rows = []
    for path in handoffs:
        where = path.relative_to(root).as_posix()
        text = _text(path)
        if text is None:
            unread.append(where)
        meta = parse_frontmatter(text or "")[0]
        hid = meta.get("id", "") if re.fullmatch(r"HND-\d{3}", meta.get("id", "")) else "?"

        did = meta.get("decision", "") if re.fullmatch(r"DEC-\d{3}", meta.get("decision", "")) else unknown
        if what := canonical("decision", decided.get(did, "")):
            did = f"{did} ({shown('decision', what, language)})"

        imported, sources = _imported(root, path, entries, whole, language)
        found = _described(knowledge, sources) if sources else {}
        if found:
            described = ", ".join(f"{rid} ({say(STATUS_WORDS[status], language)})" for rid, status in found.items())
        elif not sources:
            described = say("no-import", language)
        elif knowledge_unread:
            described = say("knowledge-unread", language)
        elif _cites(sources).search(words):
            described = say("cited-elsewhere", language, ids=", ".join(sources))
        else:
            described = say("described-no", language, ids=", ".join(sources))

        linked = ([hid] if hid != "?" else []) + list(found)

        due = _value(meta.get("check_on"))
        if due in EMPTY:
            due = no_data
        elif (when := _date(due)) is None:
            due = unknown
        elif when < day:
            due = say("past", language, date=due)
        outcome = _value(meta.get("outcome"))
        if outcome in EMPTY:
            outcome = ""
        if outcome:  # the verdict only: the rest of the line names who gave it
            word = canonical("outcome", outcome.split()[0].strip(",:;."))
            outcome = shown("outcome", word, language) if word else say("no-verdict", language)
        if text is None:
            due = outcome = unknown

        rows.append((hid, where, did, imported, described, _built(runs, linked, language), due, outcome or "-"))

    head = ("HND", *(say(key, language) for key in
                     ("head-file", "head-decision", "head-imported", "head-described", "head-built")),
            "check_on", "outcome")
    _print_table(head, rows)
    if unread:
        print("\n" + say("not-read", language, files=", ".join(unread)))
    _print_version()
    return 0


# ---------------------------------------------------------------- command line

def _parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", default=".", help="project folder")
    parser = argparse.ArgumentParser(prog="herold.py")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("inventory", parents=[common])
    new = commands.add_parser("new", parents=[common])
    new.add_argument("kind", choices=[*SINGLE, *NAMED])
    new.add_argument("--name")
    new.add_argument("--language", choices=LANGUAGES, help="only for a project that has no language yet")
    for command in ("freeze", "handoff"):
        commands.add_parser(command, parents=[common]).add_argument("file")
    for command in ("check", "progress"):
        commands.add_parser(command, parents=[common]).add_argument("--today")
    return parser


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        args = _parser().parse_args(argv)
    except SystemExit as stop:
        return int(stop.code or 0)
    root = Path(args.root)
    language = "en"  # until the project's own is known
    try:
        if not root.is_dir():
            raise Usage("no-folder", root=root)
        language = project_language(root)
        if args.command == "new":
            return cmd_new(root, args.kind, args.name, args.language)
        if args.command == "freeze":
            return cmd_freeze(root, args.file)
        if args.command == "handoff":
            return cmd_handoff(root, args.file)
        if args.command == "check":
            return cmd_check(root, args.today)
        if args.command == "progress":
            return cmd_progress(root, args.today)
        return cmd_inventory(root)
    except Usage as problem:
        print(problem.text(language), file=sys.stderr)
        return 2
    except Refused as problem:
        print(problem.text(language), file=sys.stderr)
        return 1
    except OSError as problem:
        print(problem, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
