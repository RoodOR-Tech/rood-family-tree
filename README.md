# Rood Family Archive

A source-based family history archive in plain text. It needs no particular software,
AI product or website: every record is a readable text file, and every image is an
ordinary image file.

## Just want to read it?
No coding needed. Open **`family-archive.html`** in any web browser, on a computer or
phone. It works offline and has every person, fact, document and open question, with the
source behind each fact and a search box. `facts.csv` holds the same facts for Excel.

To get the latest copy:
1. On this repository's GitHub page, click **Actions**.
2. Click the newest run with a green tick, on `main`.
3. Under **Artifacts**, click **family-archive**. Unzip it and open the file.

Relatives do not need GitHub: send them the file. It leaves out living people, but some
clippings are in copyright, so do not post it online. Copies on GitHub expire after 90
days; to make a new one, open the newest run and choose **Re-run all jobs**, or run
`python scripts/archive.py build`.

## Where do things stand?
Open the newest run under **Actions**: its summary shows how many claims are recorded, how
many are verified and what is waiting for a signature. `dashboard.html`, in the same
download, shows the same in more detail.

## What is in the folders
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
