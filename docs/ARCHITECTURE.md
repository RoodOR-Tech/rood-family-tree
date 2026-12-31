# Architecture

## Main decisions
1. **Claims hold facts; everything else holds identity.** Conflicts, uncertainty and
   sourcing are then ordinary data, not exceptions.
2. **One YAML file per record.** Readable without software, clean Git history, and few
   collisions when several agents work at once.
3. **Folders follow record type, not topic.** A census page is a source with
   `type: census`. Separate census, military and land folders would force a choice when a
   document is two things, or invite duplicates.
4. **Databases are generated.** SQLite, CSV and GEDCOM come from the records. Never edit them.
5. **Large originals live outside GitHub.** Git holds metadata, checksums and access copies.
6. **A person decides.** AI drafts on branches; reviewed statuses need a named human.

## Formats
| Format | Use | Why not the master |
|---|---|---|
| YAML | **Master records** | - |
| Markdown | Narratives and documentation | Not reliably machine-readable |
| Plain text | Transcriptions | No structure |
| JSON | Schema | Hard to hand-edit |
| CSV | Generated, for spreadsheets | Cannot hold nested evidence |
| SQLite | Generated, for queries and apps | Binary; Git cannot show changes |
| HTML | Generated reading copy and status dashboard, for people | Not editable |
| GEDCOM 5.5.1 | Generated, for genealogy programs | Loses claim status, reasoning and hypotheses |

GEDCOM 5.5.1 is used because it is widely importable. The export contains reviewed facts
only; `build --all` includes the rest. It carries core facts, not citations.

## What you asked for, and where it is
| Requested | Location |
|---|---|
| People, families, relationships, events, places | `records/` folder of that name |
| Census, immigration, military, land, vital, religious, newspaper, correspondence, oral history | `records/sources/`, by `type` |
| Primary and secondary sources | `class` on the source; `information` on each claim |
| Photographs, heirlooms | `records/artifacts/`, by `kind` |
| Conflicting evidence | Claims with `status: disputed` |
| Hypotheses, unresolved questions, research logs | `hypotheses/`, `questions/`, `research-log/` |
| Timelines | Generated: the Timeline page of `family-archive.html`, or query SQLite |
| Narratives | `narratives/` |
| Exports | `build/`; attach a copy to a yearly GitHub release |
| Future application | A separate repository that reads `archive.sqlite` |

Timeline query:

```sql
SELECT c.date_edtf, e.label, c.status, c.id
FROM claim c JOIN event e ON e.id = c.subject
WHERE c.property = 'date' ORDER BY c.date_edtf;
```

## What the checks do and do not enforce
`validate` checks structure, links, checksums, privacy flags and review requirements.
`guard` blocks a pull request that deletes a record, alters an original, or changes a
reviewed record without a new review.

`validate` also warns when a quote is not in the transcription it cites, and `guard` warns
when a transcription changes. They cannot tell whether a transcription is right, a source is real, or a review block was
typed by a human. An agent using your GitHub login looks like you, so read the diff before
merging.

GitHub rulesets make checks compulsory. They are free on public repositories, but one has to
be created: Settings, Rules, Rulesets, New branch ruleset, target `main`, require a pull
request and the `validate` check. Without it, checks show red but nothing stops a merge.
If you work alone, require the check and a pull request but **zero** approvals: GitHub does
not let you approve a pull request opened under your own account.

## Rollout
1. **Pilot:** finish the four clippings. Identify the newspapers, review the hypotheses,
   and take one claim through to a conclusion.
2. **Inventory:** list the whole collection as artifacts only, without extracting claims.
3. **Process by family line,** in batches of 10 to 20 documents.
4. **Import** any existing GEDCOM or tree as an `authored` source. Its facts arrive
   `unverified`.
5. **Application,** only if searching the files and SQLite proves inadequate.

Do not start step 3 until the pilot feels right. Changing the model is cheap at 60
records and expensive at 6,000.
