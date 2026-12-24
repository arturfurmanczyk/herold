# File formats (format 1)

All files live in `product/` of the user's project, UTF-8. Every file starts with flat
frontmatter (`key: value`, no nesting) that contains `format: 1`. Tables are found by their marker comment, read
by column position, never by heading text. The model takes the next free `CLM-` and `DEC-` number, the script gives
`TST-` and `HND-`. An ID written anywhere in `product/` must exist, so never use a made-up one as an example. Dates are `YYYY-MM-DD`. An empty cell or `-` means "none". A row whose
ID ends in `NNN` is a template row and is ignored. IDs are three digits, never reused.

## Language

The files of one project are in one language: `language: en` or `language: pl` in `state.md`. A project that already has
a `state.md` without this field is Polish. A new project takes the language of the conversation; for any other language
than these two the words below and the headings stay English and the text is in the project's language.

The skills and this file use the English words. In a Polish project write the Polish ones. The columns, headings and
fixed lines of both languages are in `templates/en/` and `templates/pl/`, in the same order. The script reads both.
Never translate an existing file, and never touch a frozen part. Field names in the frontmatter, markers, IDs and file
names are the same in both languages. Quotes stay in the language they were said in.

| Field | English | Polish |
|---|---|---|
| `Kind` (`Rodzaj`) | `fact`, `statement`, `inference`, `hypothesis` | `fakt`, `deklaracja`, `wniosek`, `hipoteza` |
| `State` (`Stan`) | `current`, `to recheck`, `to test`, `confirmed`, `refuted` | `aktualne`, `do sprawdzenia`, `do testu`, `potwierdzone`, `obalone` |
| `Decision` (`Decyzja`) | `build`, `check`, `drop` | `robimy`, `sprawdzamy`, `odpuszczamy` |
| `Novelty` (`Nowość`) | `new product`, `new group`, `feature` | `nowy produkt`, `nowa grupa`, `funkcja` |
| `stage` | `idea`, `problem check`, `solution check`, `first payers`, `growth` | `pomysł`, `sprawdzanie problemu`, `sprawdzanie rozwiązania`, `pierwsi płacący`, `wzrost` |
| `status` of a test | `draft`, `frozen`, `finished` | `szkic`, `zamrożony`, `zakończony` |
| `result` of a test | `passed`, `failed`, `inconclusive` | `zaliczony`, `niezaliczony`, `nierozstrzygnięty` |
| `outcome` of a handoff | `met`, `missed`, `inconclusive` | `osiągnięty`, `nieosiągnięty`, `nierozstrzygnięty` |
| `Valid until` (`Ważne do`), instead of a date | `review` | `przegląd` |
| nothing known | `no data`, `unknown` | `brak danych`, `nie wiadomo` |
| the owner as a source | `owner` | `właściciel` |
| lines of the frozen part | `Hypothesis`, `Who we ask`, `Threshold`, `Deadline` | `Hipoteza`, `Kogo pytamy`, `Próg`, `Termin` |

Words the script does not check, but which mean the same in every project:

| Where | English | Polish |
|---|---|---|
| `Verdict` (`Ocena`) of a group in `focus.md` | `first`, `later`, `not now` | `pierwsza`, `później`, `nie teraz` |
| `Verdict today` (`Ocena dziś`) of an advantage in `market.md` | `holds`, `outdated`, `not distinctive` | `aktualna`, `nieaktualna`, `nie wyróżnia` |
| `When to deal with it` (`Kiedy się tym zająć`) in `buyer.md` | `now`, `before the next customer contract`, `when a buyer shows up` | `teraz`, `przed następną umową z klientem`, `gdy zgłosi się kupujący` |
| `Source` (`Źródło`) of a page read by a helper | `via a helper` | `przez pomocnika` |

| File | Marker | Columns |
|---|---|---|
| `claims.md` | `<!-- herold:claims -->` | ID, Claim, Kind, Source, Checked, Valid until, Evidence, State |
| `decisions.md` | `<!-- herold:decisions -->` | ID, Date, Decision, About, Novelty, Evidence, Despite missing evidence, because; Decided by |

## Allowed values

- `Kind`: `fact`, `statement`, `inference`, `hypothesis`.
- `Source`: for `fact` and `statement` an address, a repository path or, for the owner's own answer (always a
  `statement`), `owner, YYYY-MM-DD`; for `inference` one or more `CLM-NNN`; for `hypothesis` the `TST-NNN` that
  tested it, or `-` before any test. Several sources are comma separated.
- A price, a limit or what a plan includes, as shown on the vendor's own price list, is a `fact` about the list ("the price list shows X"). What a vendor says about its product, data,
  quality or users is a `statement`, and so is a price quoted by anybody else.
- What the project's own documents record about the project (users, plans, costs, what is built) is a `fact` with
  `review`. An assumption or plan about customers written there is still a `hypothesis`.
  What they say about rivals or the market is a `statement` with the path as its source, never an `inference` or a `fact`.
- `Source` names only what was opened in this session. An address copied from a note is not a source; the note is.
- `Checked`: for a `fact` or `statement` the day the source was seen or, when only its own date is known, that date. A source dated with
  a month alone: the first day of that month, and write the month in the statement. What a person said in a conversation or a survey:
  the day they said it, never the day you read the note. For `hypothesis` before a test `-`.
- `Valid until`: required for `fact` and `statement`. Defaults: competitor price or feature 90 days after
  `Checked`, other market facts and what people outside the project said 180 days, `review` for facts about the user's own project (valid until the next review).
- `Evidence`: only for `hypothesis`, `0`-`4`: 0 guess, 1 says they would / signed up, 2 described a concrete past
  case and its cost, 3 used it and came back unprompted, 4 paid. After a test it is the highest level reached by at
  least as many people as the threshold asks for.
- `State`: `current`, `to recheck`, `to test`, `confirmed`, `refuted` (untrue, or replaced by a newer row).
- `Decision`: `build`, `check`, `drop`. In a sentence say "the decision `check`": `check` is also a script command.
- `Novelty`: `new product`, `new group`, `feature`.
- `Evidence` of a decision: `CLM-NNN` and `TST-NNN`, comma separated.

A `build` decision needs a cited hypothesis with `Evidence` at least 3 (`new product`, `new group`) or 2
(`feature`) that is not `refuted`; otherwise the column `Despite missing evidence, because` must hold the owner's reason.

`state.md` frontmatter: `format`, `language`, `product`, `stage` (`idea`, `problem check`, `solution check`,
`first payers`, `growth`), `reviewed` (date of the last review), `next_step`.

`tests/<date>-<slug>.md` frontmatter: `format`, `id` (`TST-NNN`), `status` (`draft`, `frozen`, `finished`),
`previous` (`TST-NNN` or empty), `frozen` (date), `fingerprint`, `result` (`passed`, `failed`,
`inconclusive` or empty). The frozen part is the text between `<!-- herold:frozen:start -->` and
`<!-- herold:frozen:end -->` and holds the lines `Hypothesis: CLM-NNN`, `Who we ask: ...`, `Threshold: ...`,
`Deadline: YYYY-MM-DD`.

`handoff/<date>-<slug>.md` frontmatter: `format`, `id` (`HND-NNN`), `decision` (`DEC-NNN`), `measure`,
`check_on` (date), `outcome` (empty until measured, then one line: `met`, `missed` or `inconclusive`, the
value, its date and who gave it). `measure` and `check_on` are not changed after the delivery.

`market.md`, `focus.md`, `buyer.md`: frontmatter `format` and `updated`; the body is prose and tables for people.
`private/` holds notes with personal data; its `.gitignore` is `*`.

# Script

`uv run --script "${CLAUDE_PLUGIN_ROOT}/scripts/herold.py" <command> [--root <project>]`; `--root` defaults to the
current folder.

| Command | Does |
|---|---|
| `inventory` | lists every folder with documents (count, newest change) and every skipped folder |
| `new <state\|claims\|market\|focus\|buyer\|decisions>` | creates the file from its template in the project's language, never overwrites |
| `new <test\|handoff> --name <slug>` | the same, with the date in the name and the next free ID |
| `new ... --language <en\|pl>` | the language for a project that has none yet; refused when the project has the other one |
| `freeze <test file>` | freezes the threshold: writes `status`, `frozen`, `fingerprint` |
| `handoff <handoff file>` | writes a `.docx` with the same content next to it |
| `progress [--today <date>]` | read only; what happened to each handoff, one row each (below); exit 0 also without Zavisha or Orshak |
| `check [--today <date>]` | prints a table `check, status, message, location`; statuses `ok`, `warning`, `error`; the last line of `check`, `inventory` and `progress` is the version of Herold |

`progress` prints `HND, file, decision, imported, described, built, check_on, outcome` (Polish: `HND, plik, decyzja, zaimportowane, opisane, zbudowane, check_on, outcome`) and reads, besides
`product/`, only the records of the two programs that may work after a handoff:

| Column | Proof |
|---|---|
| `imported` | Zavisha's `sources/manifest.yml`: a source with the SHA-256 of the handoff `.docx`. The same file name with other content is `unknown`; `no` only when the whole manifest was read and names neither |
| `described` | rows of tables in `knowledge/` that cite that source (`S-NNN`) and rows that name such a row in `Problem`, `Goal`, `Stories`, `Story` or `Applies to`; such a row does not inherit when it cites another source of its own, and a goal passes the link on only when its problems are linked. `no` only when no text in `knowledge/` names the source. The status is the file's (`draft`, `approved`; Polish `szkic`, `zatwierdzone`) |
| `built` | Orshak's `.orshak/runs/*/state.json` (and `.giermek/runs`, from its former name Giermek) with one of those IDs, or the `HND-NNN`, among a task's `criteria`; `yes` only for a run with status `done`, which is committed on its own branch and not known to be merged; `no proof in tests` (`bez dowodu w testach`) names what no test proves. Never `no` |
| `outcome` | the verdict word only, without the value and the name after it |

`unknown` (`nie wiadomo`) means that no record proves it either way; it is not a `no` (`nie`). A source, plan or build made another way
leaves no trace here.

The script takes the project's language from `language` in `state.md` (a `state.md` without it, or with another value,
is Polish; `check` reports another value). Without `state.md` it compares the headings of the Herold files with the
templates, and takes the first heading that only one language has. With no such file the language is English.

The messages of the script are in the language of the project (English while it is not known); the codes in `check` and
`status`, the header of the `check` table and the column names `HND`, `check_on`, `outcome` are not translated.
Wherever an empty field is a problem of its own
(who decided, the reason, the lines of the frozen part, `measure`, `check_on`), `no data` and `brak danych` are empty.

Exit code: 0 without errors (warnings allowed), 1 with an `error`, 2 for wrong usage.
