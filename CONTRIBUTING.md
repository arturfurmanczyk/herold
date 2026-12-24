# Contributing

## Checks

There is no CI on GitHub: run the checks on your own computer before you open a pull request.

```shell
uv run python -m pytest -q
claude plugin validate .
claude plugin validate plugins/herold
```

If `uv run` cannot find a suitable Python, install Python 3.11 or newer. On Windows, set `PYTHONUTF8=1` if Polish
characters come out wrong.

A change to a template or to a word the files use goes to both languages (`templates/en/`, `templates/pl/`,
`scripts/vocabulary.py`).

If you change a skill, a rule or a template, also run the cases with a real model. It calls `claude` under your own
subscription, so start with the one case you touched:

```shell
python evals/run.py --case 4 --yes
```

How the cases work and the bar before a release: [evals/README.md](evals/README.md).

## Evidence rules

The skills follow [rules.md](plugins/herold/references/rules.md). A change must keep them, above all:

- a claim has a source; a guess, an estimate or a vendor's statement is never written as a fact;
- the owner decides; a threshold or a decision is written only after their clear answer;
- the test threshold is set before the test;
- Herold contacts nobody and publishes nothing.

The same applies to the README and the examples: describe only what the skills really do and what you checked.

## Cases and examples

Invented data only: invented products, companies and people, addresses under `.example`. No real client, company or
personal data, also not "anonymised" real data. When you change a grading rule, add a passing and a failing sample to
`tests/test_evals.py`.

## Methods taken from others

A method or a text adapted from another project is listed in [THIRD_PARTY.md](plugins/herold/THIRD_PARTY.md), with the
author, the licence, the version and the file it is used in, and its licence text goes to `plugins/herold/licenses/`.
Only licences that allow this project to stay MIT for its own code.

## Reporting a problem

Open an issue. Include the version (`claude plugin list`), your operating system, the command you ran, what happened
and what you expected. Remove personal data and anything confidential from anything you paste.
