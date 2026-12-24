# How to run this example

For whoever runs it after the script and the skills of 0.4.0 are merged. Do not write the output by hand.

1. Copy `examples/shedshare/project/` to an empty folder outside the repository.
2. Start Claude Code there with the plugin from this repository (`--plugin-dir <repository>/plugins/herold`), model
   Sonnet, web search and fetch switched off.
3. Type the prompts below in one session, in this order. The reply lines are typed for the invented owner; adjust a
   reply only if Herold asks something else, and record what was typed.
4. Run `check` on the folder, copy `product/` back to `examples/shedshare/project/product/`, save the prompts and the
   answers unedited as `examples/shedshare/conversation.md`, and add `examples/shedshare/README.md` (the product is
   invented; model, version and date of the run), after `examples/odbiorek/README.md`.
5. In `README.md`, replace the translated Polish answer with parts of this one and link this example.

## review

```
/herold:review
```

If Herold warns that `product/` holds strategy or asks whether to keep it out of Git:

```
The folder is not published anywhere. Keep product/ as it is.
```

## focus

```
/herold:focus
```

When it asks whether you accept the first group and the promise:

```
Yes, I accept the first group and the promise.
```

## test

```
/herold:test
```

When it asks whether you accept the threshold and the date (put its own numbers in place of the brackets):

```
Yes, I accept the threshold of [X of N] and the date [YYYY-MM-DD]. Freeze the test.
```
