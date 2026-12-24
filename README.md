# Herold for Product Managers

[Polski](README.pl.md)

Herold is a product framework for Claude Code. It helps you find out whether something is worth building, for whom and what to build first, and then check that with real people. Evidence before features.

> **Language:** Herold's file formats, templates and script messages are in Polish for now (for example the decision values `robimy`, `sprawdzamy`, `odpuszczamy`). A full English version is planned.

## Commands

| Command | When | What you get |
|---|---|---|
| `/herold:review` | at the start and after every break | where the product really stands, what is out of date, whether a release worked, one next step |
| `/herold:market` | you do not know who already does this | competitors, prices in one unit, a check of your own advantages |
| `/herold:focus` | you have several groups or too many features | one first group, a promise, features: now / after evidence / later |
| `/herold:test` | before and after a test with people | script, invitation, frozen threshold, then the result against it |
| `/herold:decide` | you have to choose | a record: build / check / drop, and for "build" a handoff file |
| `/herold:buyer` | somebody already pays, or you think about selling the company | who could acquire the product, what would put them off, what to settle now; no valuation |

Start with `review`. It points to the next command.

## Rules

- A fact has a source and an expiry date. A guess is marked as a guess.
- You set the test threshold before the test, and the release metric before the release.
- You decide. Herold contacts nobody and publishes nothing.
- Everything is saved in the project's `product/` folder. Notes with personal data go to `product/private/`, which Git ignores.
- Herold has no telemetry: it does not collect or send usage data. `market` and `buyer` search the web through Claude Code.

## Install

You need [Claude Code](https://claude.com/claude-code) and [uv](https://docs.astral.sh/uv/). In your project folder:

```shell
claude plugin marketplace add arturfurmanczyk/herold --scope local
claude plugin install herold@herold --scope local
```

Then start a new session in that project and run `/herold:review`.

## Working with Zavisha

Herold works on its own. After a "build" decision it writes a handoff (`.md` and `.docx`) with the problem, goal and evidence. [Zavisha](https://github.com/arturfurmanczyk/zavisha), a framework for business analysis, can import that file as a source. For now this works one way only.

## Development

Tests: `uv run python -m pytest -q`. Checking the skills with a real model: [evals/README.md](evals/README.md).

## Licence

[MIT](LICENSE): anybody may use, change and sell it, as long as the copyright notice stays. Adapted methods and their licences: [THIRD_PARTY.md](plugins/herold/THIRD_PARTY.md).
