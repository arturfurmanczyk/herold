# Example: Odbiorek

**The product is invented.** Odbiorek (pre-orders with pick-up for small bakeries), its owner and the people `R1`-`R3`
do not exist. **The files are real output:** the three notes were written by hand, then `review`, `focus` and `test`
were run on them with Sonnet and Herold 0.2.2, and the result was copied here unchanged. The files are in Polish.

*Po polsku: produkt jest zmyślony, a pliki w `project/product/` to prawdziwy wynik poleceń uruchomionych na trzech
ręcznie napisanych notatkach.*

| What | Where |
|---|---|
| Input: what the project had before Herold | [project/README.md](project/README.md), [plan](project/notatki/plan.md), [conversations](project/notatki/rozmowy.md) |
| The commands, the two replies and Herold's answers | [conversation.md](conversation.md) |
| Where the product stands | [state.md](project/product/state.md) |
| Claims with sources and evidence levels | [claims.md](project/product/claims.md) |
| First group, promise, features | [focus.md](project/product/focus.md) |
| A test with a frozen threshold (not run yet) | [the test file](project/product/tests/2026-12-24-czy-piekarnie-traca-na-zgadywaniu.md) |

`market` and `buyer` were not run: they search the web, and there is nothing to find about an invented product.
`decide` comes after the test results.

To check the files, from the repository root:

```shell
uv run --script plugins/herold/scripts/herold.py check --root examples/odbiorek/project
```

The results of a run differ from one time to the next.
