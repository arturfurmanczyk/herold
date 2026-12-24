# Example: Shedshare

**The product is invented.** Shedshare (loan records for neighbourhood tool libraries), its owner and the people
`R1`-`R3` do not exist. **The files are real output:** the project README and the two notes were written by hand, then
`review`, `focus` and `test` were run on them with Sonnet and Herold 0.4.0, and the result was copied here unchanged.

| What | Where |
|---|---|
| Input: what the project had before Herold | [project/README.md](project/README.md), [plan](project/notes/plan.md), [conversations](project/notes/conversations.md) |
| The commands, the replies and Herold's answers | [conversation.md](conversation.md) |
| Where the product stands | [state.md](project/product/state.md) |
| Claims with sources and evidence levels | [claims.md](project/product/claims.md) |
| First group, promise, features | [focus.md](project/product/focus.md) |
| A test with a frozen threshold (not run yet) | [the test file](project/product/tests/2026-12-24-lost-loans.md) |

`market` and `buyer` were not run: they search the web, and there is nothing to find about an invented product.
`decide` comes after the test results.

To check the files, from the repository root:

```shell
uv run --script plugins/herold/scripts/herold.py check --root examples/shedshare/project
```

It warns about five facts that rest on notes older than the review; that is expected here. The results of a run differ
from one time to the next.
