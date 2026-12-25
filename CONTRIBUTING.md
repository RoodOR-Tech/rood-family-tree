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
2. Write or edit a conclusion (`K`) explaining the reasoning, and link it from the claim.
3. Set the status and add the review block to both, yourself:

       review: { by: "human:Your Name", date: "2027-01-15" }

4. Merge. Your merge is the approval.

## Two branches took the same ID
Git reports a conflict on the file. Whichever is not yet on `main` takes a new number.
