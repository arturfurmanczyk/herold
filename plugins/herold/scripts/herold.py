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

TEMPLATES = Path(__file__).resolve().parent.parent / "templates" / "pl"
MANIFEST = TEMPLATES.parent.parent / ".claude-plugin" / "plugin.json"
SINGLE = ("state", "claims", "market", "focus", "buyer", "decisions")
NAMED = {"test": ("tests", "TST"), "handoff": ("handoff", "HND")}

CLAIMS_MARKER = "<!-- herold:claims -->"
DECISIONS_MARKER = "<!-- herold:decisions -->"
FROZEN = re.compile(r"<!-- herold:frozen:start -->(.*?)<!-- herold:frozen:end -->", re.DOTALL)
CITED = re.compile(r"\b(?:CLM|TST|DEC|HND)-\d{3}\b")

OUTCOMES = ("osiągnięty", "nieosiągnięty", "nierozstrzygnięty")
KINDS = ("fakt", "deklaracja", "wniosek", "hipoteza")
LEVELS = ("0", "1", "2", "3", "4")
STATES = ("aktualne", "do sprawdzenia", "do testu", "potwierdzone", "obalone")
DECISIONS = ("robimy", "sprawdzamy", "odpuszczamy")
NOVELTIES = ("nowy produkt", "nowa grupa", "funkcja")
STAGES = ("pomysł", "sprawdzanie problemu", "sprawdzanie rozwiązania", "pierwsi płacący", "wzrost")
TEST_STATUSES = ("szkic", "zamrożony", "zakończony")
RESULTS = ("zaliczony", "niezaliczony", "nierozstrzygnięty")
REVIEW = "przegląd"

# What `progress` reads of the programs that work after a handoff (Zavisha, Giermek).
LINKABLE = ("PROB", "GOAL", "EP", "US", "AC", "REQ", "NFR")
ARTIFACT_ID = re.compile(rf"(?:{'|'.join(LINKABLE)})-\d+")
ANY_SOURCE = re.compile(r"(?<![\w-])(?:S|INT)-\d+")
UPSTREAM = ("Problem", "Goal", "Stories", "Story", "Applies to")  # columns that name what a row follows from
ARTIFACT_STATUSES = {"draft": "szkic", "approved": "zatwierdzone"}
RUN_STATUSES = ("new", "running", "done", "waiting", "failed", "paused")
CLOSED = ("private", "raw", "secrets")

DOCUMENTS = (".md", ".txt", ".docx", ".pdf", ".xlsx", ".pptx")
SKIPPED = (".git", "node_modules", ".venv", "venv", "dist", "build", "__pycache__", "worktrees", "raw", "secrets",
           ".claude", ".agents")


class Refused(Exception):
    """The command cannot do what was asked (exit 1)."""


class Usage(Exception):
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
            found.setdefault(key.strip(), _value(value))
    return found


# ---------------------------------------------------------------- files

def _read(path: Path) -> str:
    try:
        return path.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        raise Refused(f"Plik {path.name} nie jest zapisany w UTF-8.") from None


def _create(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(path, "xb") as file:
            file.write(data)
    except FileExistsError:
        raise Refused(f"Plik {path} już istnieje, nie nadpisuję.") from None


def _existing(root: Path, name: str) -> Path:
    for path in (root / name, Path(name)):
        if path.is_file():
            return path
    raise Usage(f"Nie ma pliku {name}.")


def _product_files(product: Path) -> list[Path]:
    """Herold's Markdown files; private notes, trial kits and hidden folders are never read."""
    return sorted(
        path for path in product.rglob("*.md")
        if path.is_file() and path.relative_to(product).parts[0] not in ("private", "trial")
        and not any(part.startswith(".") for part in path.relative_to(product).parts)
    )


# ---------------------------------------------------------------- new

def _next_id(product: Path, prefix: str) -> str:
    used = [0]
    for path in _product_files(product):
        used += map(int, re.findall(rf"\b{prefix}-(\d{{3}})\b", path.read_bytes().decode("utf-8", "replace")))
    if max(used) >= 999:
        raise Refused(f"Skończyły się numery {prefix}.")
    return f"{prefix}-{max(used) + 1:03d}"


def cmd_new(root: Path, kind: str, name: str | None) -> int:
    product = root / "product"
    today = date.today().isoformat()
    template = _normalise(_read(TEMPLATES / f"{kind}.md"))
    if kind in NAMED:
        if name is None or not re.fullmatch(r"[a-z0-9-]+", name):
            raise Usage("Podaj --name złożone z małych liter a-z, cyfr i myślników.")
        folder, prefix = NAMED[kind]
        path = product / folder / f"{today}-{name}.md"
        text = template.replace(f"{prefix}-NNN", _next_id(product, prefix), 1)
    else:
        if name is not None:
            raise Usage(f"--name nie dotyczy pliku {kind}.")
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
    path = _existing(root, name)
    text = _read(path)
    meta, body = parse_frontmatter(text)
    if meta.get("format") != "1" or not meta.get("id", "").startswith("TST-"):
        raise Refused("To nie jest plik testu (format: 1, id: TST-NNN).")
    if meta.get("status") != "szkic" or _value(meta.get("fingerprint")) or _value(meta.get("frozen")):
        raise Refused("Test jest już zamrożony. Zmieniony próg to nowy test z polem previous.")
    part = FROZEN.search(body)
    if not part:
        raise Refused("Brak części między znacznikami herold:frozen:start i herold:frozen:end.")
    lines = _frozen_lines(part.group(1))
    missing = [key for key in ("Hipoteza", "Kogo pytamy", "Próg", "Termin")
               if lines.get(key, "") in ("", "brak danych")]
    if missing:
        raise Refused("Puste pola: " + ", ".join(missing) + ".")
    if not re.search(r"\bCLM-\d{3}\b", lines["Hipoteza"]):
        raise Refused("Hipoteza musi wskazywać twierdzenie CLM-NNN.")
    if _date(lines["Termin"]) is None:
        raise Refused("Termin musi być datą RRRR-MM-DD.")
    fields = {"status": "zamrożony", "frozen": date.today().isoformat(), "fingerprint": fingerprint(part.group(1))}
    path.write_bytes(_set_fields(text, fields).encode("utf-8"))
    print(f"Zamrożony {meta['id']}: próg i termin zapisane.")
    return 0


# ---------------------------------------------------------------- check

class Report:
    def __init__(self) -> None:
        self.rows: list[tuple[str, str, str, str]] = []

    def error(self, check: str, message: str, location: str) -> None:
        self.rows.append((check, "error", message, location))

    def warning(self, check: str, message: str, location: str) -> None:
        self.rows.append((check, "warning", message, location))

    def allowed(self, name: str, value: str, values: tuple[str, ...], location: str) -> None:
        if value not in values:
            shown = f"„{value}”" if value else "puste"
            self.error("herold.value", f"{name}: {shown}; dozwolone: {', '.join(values)}.", location)


def _rows(report: Report, text: str, marker: str, width: int, prefix: str, where: str) -> list[tuple[str, list[str]]]:
    """Table rows of the right width; a wrong width or ID is reported."""
    table = _table(text, marker)
    if table is None:
        report.error("herold.format", f"Brak tabeli ze znacznikiem {marker}.", where)
        return []
    good = []
    for number, cells in table:
        location = f"{where}:{number}"
        if len(cells) != width:
            report.error("herold.format", f"Wiersz ma {len(cells)} komórek zamiast {width}.", location)
        elif not re.fullmatch(rf"{prefix}-\d{{3}}", cells[0]):
            report.error("herold.value", f"ID „{cells[0]}” nie ma postaci {prefix}-NNN.", location)
        else:
            good.append((location, cells))
    return good


def run_checks(root: Path, today: date) -> list[tuple[str, str, str, str]]:
    product = root / "product"
    if not product.is_dir():
        return [("herold.format", "warning",
                 "Brak folderu product/. Zacznij od /herold:review.", "product/")]
    report = Report()
    files: dict[str, tuple[dict[str, str], str, str]] = {}  # path in product/ -> meta, body, whole text
    for path in _product_files(product):
        name = path.relative_to(product).as_posix()
        where = f"product/{name}"
        try:
            text = _read(path)
        except (Refused, OSError) as problem:
            report.error("herold.format", str(problem), where)
            continue
        meta, body = parse_frontmatter(text)
        if meta.get("format") != "1":
            report.error("herold.format", "Brak `format: 1` w nagłówku pliku.", where)
        files[name] = (meta, body, text)

    defined: dict[str, str] = {}  # ID -> where it was defined

    def define(identifier: str, location: str) -> None:
        if identifier in defined:
            report.error("herold.id", f"{identifier} występuje drugi raz (także {defined[identifier]}).", location)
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
                    report.error("herold.value", f"id „{identifier}” nie ma postaci {prefix}-NNN.", f"product/{name}")

    for name, (_, _, text) in files.items():
        for identifier in sorted(set(CITED.findall(text))):
            if identifier not in defined:
                message = f"Wskazany {identifier} nie istnieje."
                home = {"CLM": "claims.md", "DEC": "decisions.md"}.get(identifier[:3])
                if home and home not in files:
                    message = f"Wskazany {identifier} nie istnieje: brak pliku product/{home}."
                report.error("herold.id", message, f"product/{name}")

    state = files.get("state.md", ({},))[0]
    reviewed = _date(state.get("reviewed"))
    if "state.md" in files:
        if _value(state.get("stage")):
            report.allowed("stage", state["stage"], STAGES, "product/state.md")
        if _value(state.get("reviewed")) and reviewed is None:
            report.error("herold.value", "reviewed nie jest datą RRRR-MM-DD.", "product/state.md")

    unsettled: dict[str, str] = {}  # CLM -> why an inference from it needs checking
    hypotheses: dict[str, int] = {}  # CLM of a hypothesis -> evidence level
    for location, (cid, _, kind, source, checked, valid, level, status) in claims:
        kind, source, valid, level, status = (_value(x) for x in (kind, source, valid, level, status))
        report.allowed("Rodzaj", kind, KINDS, location)
        report.allowed("Stan", status, STATES, location)
        if kind == "hipoteza":
            report.allowed("Dowód", level, LEVELS, location)
            if level in LEVELS and status != "obalone":
                hypotheses[cid] = int(level)
        elif level:
            report.error("herold.value", "Dowód (0-4) wpisuje się tylko przy hipotezie.", location)

        if kind in ("fakt", "deklaracja", "wniosek") and not source:
            report.error("herold.claim-source", f"{cid}: {kind} bez źródła.", location)
        elif kind == "wniosek" and not re.search(r"\bCLM-\d{3}\b", source):
            report.error("herold.claim-source", f"{cid}: wniosek musi wskazywać twierdzenia CLM-NNN.", location)

        seen, until = _date(checked), _date(valid)
        if kind in ("fakt", "deklaracja") and (seen is None or (until is None and valid != REVIEW)):
            report.error("herold.claim-date", f"{cid}: brak poprawnej daty Sprawdzono lub Ważne do.", location)
        expired = until is not None and until < today
        if valid == REVIEW:
            expired = seen is not None and reviewed is not None and seen < reviewed
        if expired:
            since = "nie sprawdzono przy ostatnim przeglądzie" if valid == REVIEW else f"ważne do {until}"
            report.warning("herold.claim-expired", f"{cid}: {since}.", location)
            unsettled[cid] = "stracił ważność"
        if status in ("obalone", "do sprawdzenia"):
            unsettled[cid] = f"ma stan „{status}”"

    for location, cells in claims:
        if _value(cells[2]) == "wniosek":
            for cited in re.findall(r"\bCLM-\d{3}\b", cells[3]):
                if cited in unsettled:
                    report.warning("herold.inference-stale",
                                   f"{cells[0]}: wniosek opiera się na {cited}, który {unsettled[cited]}.", location)

    for location, (did, when, what, _, novelty, evidence, reason, who) in decisions:
        what, novelty = _value(what), _value(novelty)
        report.allowed("Decyzja", what, DECISIONS, location)
        report.allowed("Nowość", novelty, NOVELTIES, location)
        if _value(when) and _date(when) is None:
            report.error("herold.value", "Data nie ma postaci RRRR-MM-DD.", location)
        if _value(who) in ("", "brak danych"):
            report.error("herold.decision-owner", f"{did}: nie wpisano, kto zdecydował.", location)
        if what == "robimy" and _value(reason) in ("", "brak danych"):
            needed = 2 if novelty == "funkcja" else 3
            if not any(hypotheses.get(cid, -1) >= needed for cid in re.findall(r"\bCLM-\d{3}\b", evidence)):
                report.error("herold.decision-evidence",
                             f"{did}: „robimy” wymaga nieobalonej hipotezy z dowodem co najmniej {needed} "
                             "albo powodu w „Mimo braku dowodu, bo”.", location)

    for name, (meta, body, _) in files.items():
        where = f"product/{name}"
        if name.startswith("tests/"):
            _check_test(report, meta, body, today, where)
        if name.startswith("handoff/"):
            check_on = _date(meta.get("check_on"))
            absent = [key for key in ("measure", "check_on") if _value(meta.get(key)) in ("", "brak danych")]
            if absent and _value(meta.get("decision")):
                report.warning("herold.outcome-unmeasurable", f"Nie da się potem ocenić skutku, brakuje: {', '.join(absent)}.",
                               where)
            outcome = _value(meta.get("outcome"))
            if outcome and outcome.split()[0].strip(",:;.") not in OUTCOMES:
                report.warning("herold.outcome-verdict", f"outcome ma zaczynać się od: {', '.join(OUTCOMES)}.", where)
            if _value(meta.get("check_on")) and check_on is None:
                report.error("herold.value", "check_on nie jest datą RRRR-MM-DD.", where)
            elif check_on and check_on < today and not outcome:
                report.warning("herold.outcome-due", f"Skutek miał być sprawdzony {check_on}, a outcome jest pusty.",
                               where)

    if not report.rows:
        absent = [f"{kind}.md" for kind in SINGLE if f"{kind}.md" not in files]
        message = "Nic do zgłoszenia." + (f" Jeszcze nie ma: {', '.join(absent)}." if absent else "")
        return [("herold", "ok", message, "product/")]
    return report.rows


def _check_test(report: Report, meta: dict[str, str], body: str, today: date, where: str) -> None:
    status, result = _value(meta.get("status")), _value(meta.get("result"))
    frozen, stored = _value(meta.get("frozen")), _value(meta.get("fingerprint"))
    report.allowed("status", status, TEST_STATUSES, where)
    if result:
        report.allowed("result", result, RESULTS, where)
    if frozen and _date(frozen) is None:
        report.error("herold.value", "frozen nie jest datą RRRR-MM-DD.", where)
    part = FROZEN.search(body)
    if status == "zakończony" and (not result or not frozen or not stored):
        report.error("herold.test-result", "Zakończony test musi mieć result i być wcześniej zamrożony.", where)
        if not stored:
            return
    if stored or status == "zamrożony":
        if not part or fingerprint(part.group(1)) != stored:
            report.error("herold.threshold-changed",
                         "Hipoteza, próg lub termin różnią się od zamrożonych. Zmiana to nowy test z polem previous.",
                         where)
    if status == "zamrożony" and part:
        due = _date(_frozen_lines(part.group(1)).get("Termin"))
        if due and due < today:
            report.warning("herold.test-overdue", f"Termin testu minął {due}.", where)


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
        raise Usage("--today musi być datą RRRR-MM-DD.")
    rows = run_checks(root, day)
    _print_table(("check", "status", "message", "location"), rows)
    _print_version()
    return 1 if any(row[1] == "error" for row in rows) else 0


# ---------------------------------------------------------------- inventory

def cmd_inventory(root: Path) -> int:
    found: list[tuple[str, int, str]] = []
    skipped: list[tuple[str, str]] = []
    top = os.path.realpath(root)

    def name_of(path: str) -> str:
        return Path(os.path.relpath(path, top)).as_posix()

    def unreadable(problem: OSError) -> None:
        skipped.append((name_of(problem.filename), "brak dostępu"))

    def is_link(folder: str, name: str) -> bool:
        # Also true for Windows junctions, which os.walk would follow.
        path = os.path.join(folder, name)
        return os.path.normcase(os.path.realpath(path)) != os.path.normcase(path)

    for folder, folders, files in os.walk(top, onerror=unreadable):
        kept = []
        for name in sorted(folders, key=str.casefold):
            path = os.path.join(folder, name)
            if name.casefold() in SKIPPED or (folder == top and name.casefold() == "product"):
                skipped.append((name_of(path), "pomijany z zasady"))
            elif name == "vendor" and any(os.path.isfile(os.path.join(path, f)) for f in ("autoload.php", "modules.txt")):
                skipped.append((name_of(path), "cudze biblioteki"))
            elif os.path.exists(os.path.join(path, ".git")):
                skipped.append((name_of(path), "kopia robocza lub osobne repozytorium"))
            elif is_link(folder, name):
                skipped.append((name_of(path), "dowiązanie"))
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

    _print_table(("folder", "dokumenty", "najnowsza zmiana"), found)
    if skipped:
        print()
        _print_table(("pominięty folder", "powód"), skipped)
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
    path = _existing(root, name)
    meta, body = parse_frontmatter(_read(path))
    if meta.get("format") != "1" or not meta.get("id", "").startswith("HND-"):
        raise Refused("To nie jest plik przekazania (format: 1, id: HND-NNN).")
    opening = [("", f"{label}: {_value(meta.get(key)) or 'brak danych'}") for key, label in
               (("decision", "Decyzja"), ("measure", "Miernik"), ("check_on", "Data sprawdzenia"))]
    target = path.with_suffix(".docx")
    _create(target, _docx(opening + _paragraphs(body)))
    print(target)
    return 0


# ---------------------------------------------------------------- progress
# Read only. A link is stated only where a file records it; everything else is „nie wiadomo”.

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


def _imported(root: Path, handoff: Path, entries: list[dict[str, str]] | None, whole: bool) -> tuple[str, list[str]]:
    """The cell and the source ids that are proven to be this handoff."""
    if entries is None:
        there = (root / "sources" / "manifest.yml").is_file()
        return f"nie wiadomo ({'nie odczytano' if there else 'brak'} sources/manifest.yml)", []
    docx = handoff.with_suffix(".docx")
    try:
        digest = hashlib.sha256(docx.read_bytes()).hexdigest()
    except OSError:
        digest = None
    found = [e["id"] for e in entries if digest and e.get("sha256") == digest]
    if found:
        return f"tak: {', '.join(found)} (sources/manifest.yml)", found
    named = [e["id"] for e in entries if e.get("original_name") == docx.name]
    if named:
        why = "inną treść" if digest else "a pliku .docx do porównania brak"
        return f"nie wiadomo ({', '.join(named)} ma tę samą nazwę, {why})", []
    if digest is None:
        return "nie wiadomo (brak pliku .docx do porównania)", []
    if not whole:
        return "nie wiadomo (sources/manifest.yml odczytany tylko częściowo)", []
    return "nie (brak w sources/manifest.yml)", []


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
        status = ARTIFACT_STATUSES.get(meta.get("status", ""), "status nieznany")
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
        if rid in linked and found.get(rid) != ARTIFACT_STATUSES["approved"]:
            found[rid] = status
    order = lambda rid: (LINKABLE.index(rid.split("-")[0]), int(rid.split("-")[1]))
    return {rid: found[rid] for rid in sorted(found, key=order)}


def _proven(task: dict, record: object) -> bool:
    """Giermek's own rule for a done task that a test does prove."""
    if not isinstance(record, dict) or record.get("status") != "done":
        return False
    tests = record.get("criteria")
    return bool(task.get("check") and not task.get("no_test") and record.get("red") not in ("no", "not asked")
                and all(tests.values() if isinstance(tests, dict) else []))


def _runs(root: Path, unread: list[str]) -> list[tuple[str, str, list[str], set[str]]]:
    """Giermek runs: folder name, state, the IDs its tasks name as criteria, and those a test proves."""
    runs = []
    for path in sorted((root / ".giermek" / "runs").glob("*/state.json")):
        try:
            state = json.loads(_text(path) or "")
            tasks = [task for task in state["plan"] if isinstance(task, dict)]
            records = state.get("tasks") if isinstance(state.get("tasks"), dict) else {}
            named = [(c, _proven(task, records.get(str(task.get("id")))))
                     for task in tasks if isinstance(task.get("criteria"), list)
                     for c in task["criteria"] if isinstance(c, str)]
            status = state["status"] if state["status"] in RUN_STATUSES else "nieznany"
        except (ValueError, KeyError, TypeError):
            unread.append(path.relative_to(root).as_posix())
            continue
        runs.append((path.parent.name, status, [c for c, _ in named], {c for c, proven in named if proven}))
    return runs


def _built(runs: list[tuple[str, str, list[str], set[str]]], linked: list[str]) -> str:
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
                open_.setdefault(rid, []).append(f"{name}, stan {status}")

    def shown(found: dict[str, list[str]]) -> tuple[str, str]:
        ids = [rid for rid in linked if rid in found]
        return ", ".join(ids), ", ".join(sorted({run for rid in ids for run in found[rid]}))

    parts = []
    if done:
        ids, names = shown(done)
        parts.append(f"tak: {ids} (przebieg {names}, na gałęzi; scalenie: nie wiadomo)")
        if unproven := [rid for rid in linked if rid in done and rid not in proven]:
            parts.append(f"bez dowodu w testach: {', '.join(unproven)}")
    if rest := {rid: names for rid, names in open_.items() if rid not in done}:
        ids, names = shown(rest)
        parts.append(f"nieukończone: {ids} (przebieg {names})")
    return "; ".join(parts) or "nie wiadomo (żaden zapis przebiegu nie wskazuje tego przekazania)"


def cmd_progress(root: Path, today: str | None) -> int:
    day = date.today() if today is None else _date(today)
    if day is None:
        raise Usage("--today musi być datą RRRR-MM-DD.")
    handoffs = sorted((root / "product" / "handoff").glob("*.md"))
    if not handoffs:
        print("Brak przekazań w product/handoff/.")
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

        did = meta.get("decision", "") if re.fullmatch(r"DEC-\d{3}", meta.get("decision", "")) else "nie wiadomo"
        if decided.get(did) in DECISIONS:
            did = f"{did} ({decided[did]})"

        imported, sources = _imported(root, path, entries, whole)
        found = _described(knowledge, sources) if sources else {}
        if found:
            described = ", ".join(f"{rid} ({status})" for rid, status in found.items())
        elif not sources:
            described = "nie wiadomo (brak potwierdzonego importu)"
        elif knowledge_unread:
            described = "nie wiadomo (nie wszystko w knowledge/ dało się odczytać)"
        elif _cites(sources).search(words):
            described = (f"nie wiadomo (knowledge/ wymienia {', '.join(sources)}, "
                         "ale nie w wierszu problemu, celu ani wymagania)")
        else:
            described = f"nie (nic w knowledge/ nie cytuje {', '.join(sources)})"

        linked = ([hid] if hid != "?" else []) + list(found)

        due = _value(meta.get("check_on"))
        if due in ("", "brak danych"):
            due = "brak danych"
        elif (when := _date(due)) is None:
            due = "nie wiadomo"
        elif when < day:
            due += " (minął)"
        outcome = _value(meta.get("outcome"))
        if outcome == "brak danych":
            outcome = ""
        if outcome:  # the verdict only: the rest of the line names who gave it
            word = outcome.split()[0].strip(",:;.")
            outcome = word if word in OUTCOMES else "wpisany bez werdyktu"
        if text is None:
            due = outcome = "nie wiadomo"

        rows.append((hid, where, did, imported, described, _built(runs, linked), due, outcome or "-"))

    _print_table(("HND", "plik", "decyzja", "zaimportowane", "opisane", "zbudowane", "check_on", "outcome"), rows)
    if unread:
        print(f"\nNie odczytano: {', '.join(unread)}.")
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
    try:
        if not root.is_dir():
            raise Usage(f"Nie ma folderu {root}.")
        if args.command == "new":
            return cmd_new(root, args.kind, args.name)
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
        print(problem, file=sys.stderr)
        return 2
    except (Refused, OSError) as problem:
        print(problem, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
