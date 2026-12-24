# File formats (format 1)

All files live in `product/` of the user's project, UTF-8, Polish templates. Every file starts with flat
frontmatter (`key: value`, no nesting) that contains `format: 1`. Tables are found by their marker comment, read
by column position, never by heading text. The model takes the next free `CLM-` and `DEC-` number, the script gives
`TST-` and `HND-`. An ID written anywhere in `product/` must exist, so never use a made-up one as an example. Dates are `YYYY-MM-DD`. An empty cell or `-` means "none". A row whose
ID ends in `NNN` is a template row and is ignored. IDs are three digits, never reused.

| File | Marker | Columns |
|---|---|---|
| `claims.md` | `<!-- herold:claims -->` | ID, Twierdzenie, Rodzaj, Źródło, Sprawdzono, Ważne do, Dowód, Stan |
| `decisions.md` | `<!-- herold:decisions -->` | ID, Data, Decyzja, Czego dotyczy, Nowość, Dowody, Mimo braku dowodu, bo, Kto zdecydował |

Allowed values:

- `Rodzaj`: `fakt`, `deklaracja`, `wniosek`, `hipoteza`.
- `Źródło`: for `fakt` and `deklaracja` an address, a repository path or, for the owner's own answer (always a
  `deklaracja`), `właściciel, YYYY-MM-DD`; for `wniosek` one or more `CLM-NNN`; for `hipoteza` the `TST-NNN` that
  tested it, or `-` before any test. Several sources are comma separated.
- A price, a limit or what a plan includes, as shown on the vendor's own price list, is a `fakt` about the list ("the price list shows X"). What a vendor says about its product, data,
  quality or users is a `deklaracja`, and so is a price quoted by anybody else.
- What the project's own documents record about the project (users, plans, costs, what is built) is a `fakt` with
  `przegląd`. An assumption or plan about customers written there is still a `hipoteza`.
  What they say about rivals or the market is a `deklaracja` with the path as its source, never a `wniosek` or a `fakt`.
- `Źródło` names only what was opened in this session. An address copied from a note is not a source; the note is.
- `Sprawdzono`: for a `fakt` or `deklaracja` the day the source was seen or, when only its own date is known, that date. A source dated with
  a month alone: the first day of that month, and write the month in the statement. What a person said in a conversation or a survey:
  the day they said it, never the day you read the note. For `hipoteza` before a test `-`.
- `Ważne do`: required for `fakt` and `deklaracja`. Defaults: competitor price or feature 90 days after
  `Sprawdzono`, other market facts and what people outside the project said 180 days, `przegląd` for facts about the user's own project (valid until the next review).
- `Dowód`: only for `hipoteza`, `0`-`4`: 0 guess, 1 says they would / signed up, 2 described a concrete past
  case and its cost, 3 used it and came back unprompted, 4 paid. After a test it is the highest level reached by at
  least as many people as the threshold asks for.
- `Stan`: `aktualne`, `do sprawdzenia`, `do testu`, `potwierdzone`, `obalone` (untrue, or replaced by a newer row).
- `Decyzja`: `robimy`, `sprawdzamy`, `odpuszczamy`.
- `Nowość`: `nowy produkt`, `nowa grupa`, `funkcja`.
- `Dowody`: `CLM-NNN` and `TST-NNN`, comma separated.

A `robimy` decision needs a cited hypothesis with `Dowód` at least 3 (`nowy produkt`, `nowa grupa`) or 2
(`funkcja`) that is not `obalone`; otherwise the column `Mimo braku dowodu, bo` must hold the owner's reason.

`state.md` frontmatter: `format`, `product`, `stage` (`pomysł`, `sprawdzanie problemu`, `sprawdzanie rozwiązania`,
`pierwsi płacący`, `wzrost`), `reviewed` (date of the last review), `next_step`.

`tests/<date>-<slug>.md` frontmatter: `format`, `id` (`TST-NNN`), `status` (`szkic`, `zamrożony`, `zakończony`),
`previous` (`TST-NNN` or empty), `frozen` (date), `fingerprint`, `result` (`zaliczony`, `niezaliczony`,
`nierozstrzygnięty` or empty). The frozen part is the text between `<!-- herold:frozen:start -->` and
`<!-- herold:frozen:end -->` and holds the lines `Hipoteza: CLM-NNN`, `Kogo pytamy: ...`, `Próg: ...`,
`Termin: YYYY-MM-DD`.

`handoff/<date>-<slug>.md` frontmatter: `format`, `id` (`HND-NNN`), `decision` (`DEC-NNN`), `measure`,
`check_on` (date), `outcome` (empty until measured, then one line: `osiągnięty`, `nieosiągnięty` or `nierozstrzygnięty`, the
value, its date and who gave it). `measure` and `check_on` are not changed after the delivery.

`market.md`, `focus.md`, `buyer.md`: frontmatter `format` and `updated`; the body is prose and tables for people.
`private/` holds notes with personal data; its `.gitignore` is `*`.

# Script

`uv run --script "${CLAUDE_PLUGIN_ROOT}/scripts/herold.py" <command> [--root <project>]`; `--root` defaults to the
current folder.

| Command | Does |
|---|---|
| `inventory` | lists every folder with documents (count, newest change) and every skipped folder |
| `new <state\|claims\|market\|focus\|buyer\|decisions>` | creates the file from its template, never overwrites |
| `new <test\|handoff> --name <slug>` | the same, with the date in the name and the next free ID |
| `freeze <test file>` | freezes the threshold: writes `status`, `frozen`, `fingerprint` |
| `handoff <handoff file>` | writes a `.docx` with the same content next to it |
| `progress [--today <date>]` | read only; what happened to each handoff, one row each (below); exit 0 also without Zavisha or Giermek |
| `check [--today <date>]` | prints a table `check, status, message, location`; statuses `ok`, `warning`, `error`; the last line of `check`, `inventory` and `progress` is the version of Herold |

`progress` prints `HND, plik, decyzja, zaimportowane, opisane, zbudowane, check_on, outcome` and reads, besides
`product/`, only the records of the two programs that may work after a handoff:

| Column | Proof |
|---|---|
| `zaimportowane` | Zavisha's `sources/manifest.yml`: a source with the SHA-256 of the handoff `.docx`. The same file name with other content is `nie wiadomo`; `nie` only when the whole manifest was read and names neither |
| `opisane` | rows of tables in `knowledge/` that cite that source (`S-NNN`) and rows that name such a row in `Problem`, `Goal`, `Stories`, `Story` or `Applies to`; such a row does not inherit when it cites another source of its own, and a goal passes the link on only when its problems are linked. `nie` only when no text in `knowledge/` names the source. The status is the file's (`szkic`, `zatwierdzone`) |
| `zbudowane` | `.giermek/runs/*/state.json` with one of those IDs, or the `HND-NNN`, among a task's `criteria`; `tak` only for a run with status `done`, which is committed on its own branch and not known to be merged; `bez dowodu w testach` names what no test proves. Never `nie` |
| `outcome` | the verdict word only, without the value and the name after it |

`nie wiadomo` means that no record proves it either way; it is not a `nie`. A source, plan or build made another way
leaves no trace here.

Exit code: 0 without errors (warnings allowed), 1 with an `error`, 2 for wrong usage.
