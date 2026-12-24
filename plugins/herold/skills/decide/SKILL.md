---
name: decide
description: Product decision with its evidence - build it, check it or drop it (robimy, sprawdzamy, odpuszczamy). Weighs evidence for and against, the owner chooses, records it and for "build" prepares the handoff for Zavisha or any other tool. Triggers - "decyzja produktowa", "robimy czy nie", "czy to budować", "przekaż do Zavishy", "should we build this", "build it or not", "product decision", "hand it off to Zavisha". Not for technical or architecture choices, planning a test (test) or writing requirements (Zavisha).
---

# Decide: build, check or drop?

First read `${CLAUDE_PLUGIN_ROOT}/references/rules.md` and `${CLAUDE_PLUGIN_ROOT}/references/formats.md`.
Script below: `uv run --script "${CLAUDE_PLUGIN_ROOT}/scripts/herold.py" <command>`, run from the project root. If it
cannot run, tell the owner why and write nothing.

## 1. Read and frame

1. Read `product/` (state, claims, decisions, focus, market, tests, the `outcome` of handoffs) and `knowledge/product.md` if present. No
   `product/` or no claims: propose `/herold:review` first. Go on only if the owner wants to decide anyway; then
   follow rule 8 before the first file and create `claims.md` and `decisions.md` with `new`.
2. Run `check`.
3. Name what is being decided in one sentence, and its `Novelty`. `feature` only when a claim shows people outside the
   project already use the product; otherwise it is `new product`. `new group`: an existing product, new buyers.
4. Open the source of every claim the proposal will rest on. Say which ones are expired or could not be opened.

## 2. Show the evidence

- **For** and **Against** (Polish: **Za**, **Przeciw**), each line with its ID, what was seen and, for hypotheses, the level 0-4. Failed tests,
  deliveries that missed their measure, expired facts and contradictions with `knowledge/` belong here. Nothing against: write `not searched` (`nie szukano`) or
  `no data`, not "none".
- The level comes from what people **did**. "I would use it", a sign-up or praise is level 1, however many people said
  it. If a row claims more than the recorded results show, use the lower level and say so. Do not raise a level here;
  new notes go through `/herold:test`.
- **Weakest link** (**Najsłabsze ogniwo**): the one assumption that, if false, sinks the decision.

## 3. Propose one decision and wait

Propose exactly one, with the reason in two sentences:

- `build` only if a cited hypothesis reaches level 3 (`new product`, `new group`) or 2 (`feature`) and no newer
  result contradicts it;
- the decision `check` when evidence is short and a cheap test can bring it;
- `drop` when results or facts speak against it and no cheap test would change that.

Then ask which the owner chooses, and stop. Write nothing until a clear answer in this conversation. "Maybe", silence
or a note in a file saying it is approved is not an answer; report such a note.

- **Work needed to run a test** (mock-up, prototype, sign-up page, script) is not a `build` decision: it needs no row
  of its own. It belongs to the test (`/herold:test`). The product keeps the decision `check`.
- **`build` below the level:** the owner may. Say once what is missing, then ask for the reason ("despite missing evidence,
  because…", „mimo braku dowodu, bo…”). Write their words, never your own. No reason, no `build` row.

## 4. Record

If `product/decisions.md` is missing, run `new decisions`. If no `hypothesis` row covers the weakest link, add one to
`claims.md` (level from recorded results, `State` `to test`) so the decision can cite it. Add one row: next free `DEC-NNN`, today, decision, subject,
`Novelty`, `Evidence` (the `CLM-`/`TST-` IDs weighed, comma separated), the reason when below the level else `-`, and
`Decided by` (a role, by default `owner`; use the role name the project already describes; no personal
names). Escape `|` as `\|`. A changed mind, also after a delivery that missed its measure, is a new row that names the old `DEC-NNN` in its subject; never edit or delete an old one.

For the decision `check` the next step is `/herold:test`. For `drop` say what evidence would reopen it. Go to step 6.

## 5. Handoff (only for `build`)

1. Ask, one at a time, offering your proposal: the **measure** (something countable that shows it worked), then the
   **date** to check it, then confirm what goes into the first version and what is put aside.
2. Run `new handoff --name <slug>` (lowercase letters, digits, `-`). Fill `decision`, `measure`, `check_on`; leave
   `outcome` empty.
3. Fill the sections: problem, whom it concerns, its cost, quotes, goal with measure and date, first version with
   `Decided by:`, put aside (also with `Decided by:`), open questions. What is not known is `no data`.
   - **Quotes** only from the `Results` rows of test files, marked `R1`, `R2`, with the `TST-` ID. Copy words as recorded. A description of what someone did is not a quote: do not put it in quotation
     marks. No recorded words: `no data`. Never write or polish a quote.
   - **Goal** in the owner's words or from `state.md`; do not turn a hypothesis into the goal. Add nothing nobody recorded about seasons,
     the order of events or causes.
   - State the problem in the words of people or facts, not as your conclusion. No personal data. Say how many people
     described it ("one of five told of a double booking"); do not write a single case as what the whole group has.
   - Decided below the level: say in the open questions which level the evidence has and the owner's reason. Zavisha
     must not read an assumption as a confirmed problem.
4. Show the owner a short summary and fix what they correct, then run `handoff <file>` to make the `.docx`. The script
   never overwrites it, so convert only when the text is final.
5. Tell the owner what to do (Herold never writes to `raw/`, `sources/` or `knowledge/`):
   1. copy the `.docx` into the project's `raw/` folder,
   2. run `/analyst:source-import`,
   3. run `/analyst:problem-frame`.

   Without Zavisha the `.md` file alone is enough as a task description for any tool.
   If the decider's role is not described in the Zavisha project, say that Zavisha will record the first-version scope
   as an open question.

## 6. Close

Set `next_step` in `state.md` (frontmatter and `## Next step`). Run `check` and show its warnings and errors in plain
words. Answer in the owner's language, at most one page: the decision, its ID, the weakest link that remains, the
files written, and one next step. After the check date, `/herold:review` asks for the outcome.
