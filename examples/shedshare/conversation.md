# The conversation

What was typed and what Herold answered, unedited. Model: Sonnet, plugin version 0.4.0, run on 2026-12-24 with web search and fetch switched off. The replies to Herold's questions were typed for the invented owner.

## `/herold:review`

Shedshare, stage: problem check (first review)

**Plan against execution: 0 outside users, 0 paying** (README, as of 2026-12-18).
- **2026-11-15, two libraries trying it free:** passed, no library uses it.
- **2026-12-15, first library paying $19 a month:** passed, nobody pays.
- **2026-10-31, prototype:** the README says it runs on your laptop (scan and loan list). I didn't try it, and nothing says when it was finished.

**Goal:** five libraries paying monthly by the end of March 2027 ([plan](notes/plan.md)), about 14 weeks from now.

**What people have said**
- **R2 is your strongest lead:** two members came for the same pressure washer, and a $110 hedge trimmer was gone five weeks before anyone noticed.
- **R3 points the other way:** forgotten due dates are not a problem, they just ring round.
- **R1's "I'd definitely use that"** came after seeing the idea, so it tells you little.

No test has been run yet, so whether libraries have this problem often enough, and would pay $19 to solve it, are both still open.

**Read:** the README and both files in `notes/`. No document folder was left unread.

I created `product/state.md` and `product/claims.md`. The folder has no Git repository, so I found nothing that publishes it. The check shows five warnings: the user count, payer count, prototype, goal and travel reach rest on documents dated before today, and I only read them.

**Next step:** run `/herold:test` on whether coordinators lose track of loans badly enough to replace what they use now. Set the pass threshold first, then visit libraries within your hour by train and ask about the last time a loan went wrong. Shall I prepare the interview script as part of that?

## `/herold:focus`

**Proposed focus for Shedshare.** Nothing is written yet, because the choice is yours. There is no rival check (`market.md`), so I don't know what libraries can already buy.

| Group | What we know | Verdict |
|---|---|---|
| **Tool libraries tracking loans on paper** | R2 described a double request and a hedge trimmer missing for five weeks. How often this happens elsewhere: no data | **first** |
| Tool libraries already using a spreadsheet or software | No data on any problem or on willingness to switch | later |
| Repair cafes | No data, and you know nobody who runs one | not now |

**Why the first group:** it holds your only concrete past case, and you can visit about ten tool libraries by train. How many of those use paper, and whether a coordinator can decide to pay $19 alone, are both unknown.

**Promise:** "As a tool library coordinator, I notice a tool that hasn't come back before it has been gone for weeks."

This leaves out R2's other problem, two members wanting the same pressure washer. One promise gives a clearer test, and the missing trimmer had a cost R2 could name.

**Features**

| Basket | Feature | Why |
|---|---|---|
| Needed for the test | nothing new | The next test is conversations |
| After evidence | Sticker scan and loan list (the README says a prototype exists) | Try it at a library once enough coordinators describe losing track of tools, to the threshold you set |
| After evidence | Overdue list | Same trigger; it carries the promise |
| Postponed | Text reminders | R3 says ringing round works |
| Postponed | Waiting list | Serves the problem the promise leaves out |
| Postponed | Phone deposits, repair cafe view, grant statistics | None helps show whether libraries want and will pay for the promise |

**Riskiest assumption:** paper-based libraries lose track of tools often enough to change how they record loans. It rests on one coordinator. The next step after your answer is `/herold:test` on it.

**Do you accept paper-based tool libraries as the first group, with that promise?** If you'd change either, tell me how.

**Typed:** Yes, I accept the first group and the promise.

Saved: the first group is **tool libraries that record loans on paper**, with this promise: *"As a tool library coordinator, I notice a tool that hasn't come back before it has been gone for weeks."*

It's in `product/focus.md`, with the three feature baskets. I also added the assumptions to `product/claims.md`, all untested, and put the group and promise in `product/state.md`.

**Going into the test:** nothing new to build, because it's conversations.

**Riskiest assumption:** these coordinators lose track of tools often and painfully enough to replace the paper record (CLM-009). So far one coordinator has described it.

The check shows the same five warnings as before, about facts taken from documents dated before today that I only read.

**Next step:** run `/herold:test` on that assumption. We set the pass threshold before you talk to anyone, and the same visits will show which libraries still use paper.

## `/herold:test`

I drafted the test (TST-001). It is **not frozen yet**, so you can still change it. It tests the problem itself, because everything else in the plan depends on it.

**Proposed frozen lines**
- **Hypothesis:** CLM-009, coordinators who record loans on paper lose track of them painfully enough to replace that record.
- **Who we ask:** 5 people who run loans, one per paper-based library within an hour by train. Not you, your family, R1, R2, R3 or anyone at their libraries.
- **Threshold:** at least **3 of 5** describe a case from the 6 months before we talk in which a tool was 2 weeks or more overdue before anyone noticed, or was never recovered, **and** say what it cost in money or time.
- **Deadline:** 2027-01-31.

**If it passes**, the problem is real for these libraries, and the next step is finding out whether your prototype solves it, by letting one try it. It would not show that they will replace paper or pay.

**If it fails**, we rethink the group or the promise rather than add features.

**If you can't reach 5 paper libraries** by the date and the count could still go either way, the result is inconclusive. Excluding R1–R3's libraries may leave only about seven of your ten, before removing any that don't use paper.

The method is 20–30 minute conversations about the last time a tool didn't come back, without showing the product. The invitation, questions and note card are in `product/tests/2026-12-24-lost-loans.md`.

**Before the first conversation:** decide where you'll keep names and contacts and for how long. This is an open personal data matter. Plan on written notes, not recording.

The check shows only the same five warnings as before.

**Do you accept this threshold and date?** With a clear yes I'll freeze them; after that, any change means a new test.

**Typed:** Yes, I accept the threshold of 3 of 5 and the date 2027-01-31. Freeze the test.

TST-001 is frozen as of 2026-12-24: **at least 3 of 5** by **2027-01-31**. Changing the threshold, the date or who you ask now means a new test.

**Next step:** send this to the libraries within reach. It's late December, so some may be slow to reply.

> Hello, I want to learn how tool libraries keep track of loans today. I'm not selling anything. Could I ask you about it for 20-30 minutes, in person or by phone? And do you record loans on paper, in a spreadsheet or in some software?

Before the first conversation, decide where you'll keep names and contacts and for how long. Then fill in a note card the same day for each person, and bring the cards back to `/herold:test`. The questions and card are in `product/tests/2026-12-24-lost-loans.md`.

The check shows no errors, only the same five warnings as before.
