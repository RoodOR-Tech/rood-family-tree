# Rood Family Archive

A source-based family history archive in plain text. It needs no particular software,
AI product or website: every record is a readable text file, and every image is an
ordinary image file.

## How to read it
- `records/`: one small file per person, event, source, claim and so on
- `transcriptions/`: exact text of each document
- `media/`: images as received
- `narratives/`: written family history, citing the records
- `narratives/family-tree.svg`: the family tree, drawn from the records by `python scripts/tree.py`
- `docs/ARCHITECTURE.md`: why it is built this way, and what lives elsewhere

Each file is named by a permanent ID. `P` person, `F` couple, `B` relationship,
`E` event, `L` place, `S` source, `T` citation, `A` artifact, `C` claim,
`H` hypothesis, `K` conclusion, `Q` question, `R` research activity.

**To check a fact:** open the claim (`C`), follow its citation (`T`) to the artifact
(`A`), then read the transcription or look at the image.

**To judge a fact:** look at the claim's `status`. Only `established` and `probable`
are conclusions a person has reviewed. Definitions are in `RESEARCH-STANDARDS.md`.

## Working on it
People: `CONTRIBUTING.md`. AI agents: `AGENTS.md`.
