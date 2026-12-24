---
name: focus
description: Picks one first customer group, writes one promise sentence and sorts features into needed for the test, after evidence and postponed. Use for "dla kogo to robić", "kto zapłaci pierwszy", "co budować najpierw", "od czego zacząć", "who is this for", "first segment", "who will pay first", "where to start", "beachhead", "what to build first", "prioritise features". Not for researching rivals (market), running a test (test), the final go or no-go (decide) or writing requirements and stories.
---

# Focus: who pays first and what to build

First read `${CLAUDE_PLUGIN_ROOT}/references/rules.md` and `${CLAUDE_PLUGIN_ROOT}/references/formats.md`.

Order: read, compare, propose, **wait for the owner**, write.

## 1. Read

1. `product/` (state, claims, market, buyer, tests) and, through `inventory`, the project's own notes on users,
   personas, plans and features.
2. Note which groups the project or the owner has named, what people outside the project actually did, and
   which features exist, are planned or are promised.
3. With no `market.md`, continue, but say that the choice has not been checked against rivals.
4. A group or promise the project has already approved is read, not replaced. Report a conflict with it.
   If `focus.md` already names a first group, show what you would change, on what new evidence, and which
   tests and hypotheses belonged to the old choice.

## 2. Compare the groups

Three to six groups. A group is people in **one buying situation**: the same job, the same trigger, the same
person who pays. Split "small companies" or "everyone who has meetings" until that holds.

For each fill the template's columns:

- how often the problem happens;
- what it costs them (time, money, a lost client), as something that happens, not a feeling;
- who decides about buying, and whether the user can decide alone;
- how to reach them: a concrete place or list the owner has access to now;
- `Verdict`: `first`, `later` or `not now` (Polish: `pierwsza`, `później`, `nie teraz`), with the reason in a few words. No points, no weighted sums.

Each cell that is not backed by a claim says `no data` or is marked as a hypothesis. A large group or a
strong need is not evidence by itself. When no group has any evidence, still propose one, and call it a bet to
be tested, not a finding.

## 3. Propose one first group

Prefer, in this order:

1. the owner can reach several of them within two weeks (without that nothing can be tested);
2. the problem happens often and its cost is visible to them;
3. the person who suffers decides about paying;
4. rivals serve them badly (from `market.md`; "nobody sells to them" may also mean nobody buys).

When two groups stay close, say what would settle it and ask that one question, usually whom the owner can
reach. Do not break the tie by adding scores.

One group is first. The others are not dropped: they are `later` or `not now`. If the owner wants several
first, say once what it costs (several promises, several tests, no clear answer from any) and follow their
choice of which one to test first. If they will not choose, record no first group, write `no data` and
make the next step the cheapest thing that would let them choose.

## 4. One promise sentence

"Who, in what situation, gets what result." One sentence, the customer's words, one result. No list of
features, no "all in one", nothing the test version will not do. A number only if a claim holds it.

## 5. Three baskets of features

| Basket | What belongs there |
|---|---|
| Needed for the test | the minimum without which the next test cannot run; may be done by hand; may be empty when the test is interviews |
| After evidence | worth building once a named result is seen; write which result |
| Postponed | does not help answer whether anyone wants and pays for the promise |

The first basket serves the first group only; a feature that is there to keep another group possible goes
to `Postponed`. One row per feature (repeat the basket name), each with a reason. Features that already exist are not built
again; say whether the test needs them. Payments, team accounts and polish rarely belong in the first basket.
A test that fails must not be answered by adding features to it.

## 6. Get the owner's answer

Show the groups briefly, the proposed first group, the promise and the baskets, with what is still guesswork.
Ask whether they accept the first group and promise, and wait. Silence, "interesting" or a new question is not
a yes. Change what they change; their choice wins even against your advice.

## 7. Write

1. `new focus` if missing; fill it and set `updated`. Never replace an existing file.
2. Every assumption the choice depends on becomes a `hypothesis` row in `claims.md` (`new claims` if missing),
   or reuses the existing row. Typically: the group has this problem, at this frequency and cost; the promise
   answers it; this person decides and would pay; the group can be reached (where and through whom; no date, the test
   sets it).
3. `Evidence` comes only from what people did (scale in `formats.md`); no such record means `0`. The owner's
   conviction is `0`. `State` is `to test`; `Source`, `Checked` and `Valid until` are `-`.
4. List the IDs under `## Assumptions to check`, riskiest first, one line each on why.
5. When `state.md` exists, put the first group and promise there and update `next_step`.

## 8. Finish

Run `check` and explain its warnings. Answer in the owner's language, at most one page: first group, promise, what goes into the
test, the riskiest assumption, and one next step, normally `/herold:test` on that assumption.
