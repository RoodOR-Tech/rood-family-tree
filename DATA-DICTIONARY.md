# Data dictionary

One YAML file per record: `records/<folder>/<ID>.yaml`. `schema/records.schema.json` is
the machine-readable version and wins if the two differ.

## Where each fact lives
**Claims hold the facts.** Other records only establish that something exists and give it
an ID. A birth date is not in the person or event file; it is a claim about the event.
Two conflicting dates are therefore two claims, and neither overwrites the other.

| ID | Folder | Holds |
|---|---|---|
| `P` | persons | Working label and living status |
| `F` | families | A couple. One record per union, so remarriage is another `F` |
| `B` | relationships | `parent_child`, `sibling`, `step`, `guardian`, `associate`, `other` |
| `E` | events | Type, participants and roles, place |
| `L` | places | Name, historical names with dates, jurisdiction, coordinates |
| `S` | sources | What was consulted, and its class |
| `T` | citations | Exact location in a source, and the artifact seen |
| `A` | artifacts | An image, recording or object, its custody and checksum |
| `C` | claims | Subject + property + value + status + evidence |
| `H` | hypotheses | A proposed explanation or identity match, with a test |
| `K` | conclusions | Written reasoning that settles claims |
| `Q` | questions | Something unresolved |
| `R` | research-log | A search or examination, including failures |

IDs are a letter and six digits. They carry no meaning and never change.

## Claims
- `subject`: any `P F B E L A` ID. `property`: what is being asserted. Use these before
  inventing one: `name`, `sex`, `exists`, `date`, `place`, `occupation`,
  `military_service`, `affiliation`, `residence`, `role`, `cause`.
- `value`: plain-language value. `date_edtf`: machine date, required when property is `date`.
- `evidence[]`: `citation`, `information`, `evidence`, optional `quote`. A quote is exact. Use
  `...` for anything left out and `;` between fields taken from a form or table.

`exists` asserts a couple or relationship. The value says what is asserted.

## Dates
`value` keeps the wording; `date_edtf` uses Extended Date/Time Format (ISO 8601-2):

| Meaning | EDTF |
|---|---|
| Exact, month, year | `1846-08-09`, `1846-08`, `1846` |
| About, uncertain | `1846~`, `1846?` |
| Before or after | `../1880`, `1880/..` |
| Between | `1878/1880` |
| Decade | `188X` |
| Unknown | `XXXX` |

## Difficult cases
| Case | How |
|---|---|
| Multiple marriages | One `F` per union |
| Adoption, foster, donor | `B` `parent_child` with `nature`; a child may have any number |
| Uncertain parentage | Competing `B` records, each with a `possible` or `disputed` `exists` claim |
| Maiden name, spelling variants | Several `name` claims, with `name_type` |
| Historical place names | `historical_names` on `L` |
| Disputed identity | Separate `P` records and an `H`. On an approved merge, `superseded_by` |
| Two readings of one source | Two claims citing the same `T` |
| Several sources for one fact | One claim, several `evidence` entries |

## Common fields
Every record has `id` and `recorded` (`by`: `human:<name>` or `ai:<tool>`; `date`).
Optional: `notes`, `superseded_by`. `review` is written by humans only.
