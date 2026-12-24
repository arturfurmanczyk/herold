# Herold for Product Managers

[Polski](README.pl.md)

Herold is a plugin for [Claude Code](https://claude.com/claude-code) for product managers and people who build a
product on their own. It helps you find out whether something is worth building, for whom and what to build first, and
then check that with real people. Evidence before features.

> **Language:** Herold works in English and in Polish. A new project takes the language of the conversation and records
> it in `product/state.md` (`language: en` or `language: pl`); a project from an earlier version, without that field,
> stays Polish and its files need no change. For any other language the field names and headings are English and the
> text is in your language; this has not been tried.

## What an answer looks like

`/herold:review` on an invented product, a pre-order tool for small bakeries. Parts of a real answer from a Polish run,
translated (`[...]` marks what is left out):

> **Odbiorek, stage: checking the problem.** There is a prototype and one described case of a loss, but nobody outside
> uses the product. [...]
>
> **Plan against execution:** 0 outside users, 0 paying (`README.md`, as of 2026-12-18). [...]
>
> - **R2** described a concrete case: 14 loaves thrown away, and a week earlier none left at 11:00.
> - **R3** sees no problem in putting bread aside by phone.
> - **R1** says they would use it. That is a statement, not evidence. [...]
>
> **Next step:** plan a test of the problem with bakery owners through `/herold:test`, with the threshold set before the
> conversations, starting by going back to R2. [...]

The original, the input notes and every file it produced: [example](examples/odbiorek/README.md).

## Commands

| Command | When | What you get |
|---|---|---|
| `/herold:review` | at the start and after every break | where the product really stands, what is out of date, whether a release worked, one next step |
| `/herold:market` | you do not know who already does this | competitors, prices in one unit, a check of your own advantages |
| `/herold:focus` | you have several groups or too many features | one first group, a promise, features: needed for the test / after evidence / postponed |
| `/herold:test` | before and after a test with people | script, invitation, a threshold frozen before the test, then the result against it |
| `/herold:decide` | you have to choose | a record: `build` / `check` / `drop`, and for `build` a handoff file |
| `/herold:buyer` | somebody already pays, or you think about selling the company | what kinds of companies could acquire the product, what would put them off, what to settle now; no valuation |

The usual path: `review` → `market` → `focus` → `test` → you talk to people → `test` with your notes → `decide` →
build → `review` again after the check date. `review` points to the next command.

## Rules

- A fact has a source and an expiry date. A guess is marked as a guess.
- You set the test threshold before the test, and the release measure before the release.
- You decide. Herold contacts nobody and publishes nothing.
- Everything is saved in the project's `product/` folder. Notes with personal data go to `product/private/`, which Git
  ignores. `product/` holds your strategy: think before you commit it to a public repository.
- Herold has no telemetry: it does not collect or send usage data. It runs inside Claude Code, so what Claude reads is
  processed as in any Claude Code session. `market` and `buyer` search the web through Claude Code.

## Install

### Requirements

- [Claude Code](https://code.claude.com/docs/en/setup): macOS 13+, Windows 10 (1809) or newer, Ubuntu 20.04+,
  Debian 10+ or Alpine 3.19+.
- Git, to download the plugin from GitHub.
- [uv](https://docs.astral.sh/uv/getting-started/installation/), which runs Herold's script. By default uv downloads
  Python (3.11 or newer is needed) when you do not have it.

Install uv on Windows:

```powershell
winget install --id=astral-sh.uv -e
```

on macOS:

```shell
brew install uv
```

on Linux (also works on macOS):

```shell
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Herold has been tried on Windows 11 only. It has not been run on macOS or Linux.

### The plugin

In your project folder:

```shell
claude plugin marketplace add arturfurmanczyk/herold --scope local
```

```shell
claude plugin install herold@herold --scope local
```

`--scope local` turns Herold on for this project only, for you only.

## First steps

1. Start a new Claude Code session in the project folder. Some notes about the product help (a README, a plan, notes
   from conversations); Herold reads them and asks only for what is missing.
2. Run `/herold:review`. Allow Claude Code to run Herold's script when it asks.
3. Read the answer. The first run creates `product/state.md` (where you are) and `product/claims.md` (what you claim and
   how you know).
4. Do the one next step it proposes.

## Update

```shell
claude plugin marketplace update herold
```

```shell
claude plugin update herold@herold --scope local
```

Then start a new session. What changed: [CHANGELOG.md](CHANGELOG.md).

## Remove

```shell
claude plugin uninstall herold@herold --scope local
```

```shell
claude plugin marketplace remove herold --scope local
```

Your `product/` folder stays. Delete it yourself if you do not need it.

## Report a problem

Open an [issue](https://github.com/arturfurmanczyk/herold/issues). Include the version (`claude plugin list`), your
operating system, the command you ran, what happened and what you expected. Remove personal and confidential data from
anything you paste.

## Working with Zavisha

Herold works on its own. After a `build` decision it writes a handoff (`.md` and `.docx`) with the problem, goal and
evidence. [Zavisha](https://github.com/arturfurmanczyk/zavisha), a framework for business analysis, can import that
file as a source. After that `review` shows, for each handoff, whether Zavisha
imported and described it, but only where a file in the project proves it. Zavisha does not read `product/` on its own yet. Without Zavisha the `.md` file works as a task description.

## Development

Tests, skill cases and rules for changes: [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

[MIT](LICENSE): anybody may use, change and sell it, as long as the copyright notice stays. Adapted methods and their
licences: [THIRD_PARTY.md](plugins/herold/THIRD_PARTY.md).
