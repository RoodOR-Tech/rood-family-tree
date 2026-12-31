# Contributing

## Adding a document
1. Store the best-quality original in archival storage (`docs/PRESERVATION.md`).
2. Put an access copy in `inbox/`. Write down the title, date, page and website **now**;
   a clipping without them cannot be properly cited.
3. Ask an AI agent to process it, or do it yourself: artifact, source, citation,
   transcription, then claims.
4. Compare the transcription with the image.
5. Open a pull request. `validate` must pass.

## Approving a conclusion
1. Read the cited images, not the AI's summary of them.
2. On a branch, run `python scripts/archive.py sign K000001`. It shows the reasoning and the
   evidence, asks for your decision and your name, then updates the conclusion and its claims.
   Nothing changes if you stop, or if the checks fail.
3. Open a pull request and merge it. Your merge is the approval.

The same command closes a hypothesis: `sign H000005`. Only a person may run it.

## Two branches took the same ID
Git reports a conflict on the file. Whichever is not yet on `main` takes a new number.
