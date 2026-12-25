# Digital preservation

GitHub is where the knowledge lives. It is not the preservation copy of your scans.

## Where things go
| Material | Home |
|---|---|
| Records, transcriptions, narratives, documentation | GitHub |
| Images under about 5 MB | `media/` |
| Master scans, audio, video, large PDFs | Archival storage |
| Physical items | Their custodian, recorded on the artifact |
| Details of living people | Private storage, never here |

**3-2-1 rule:** three copies, two kinds of storage, one in another place. For example an
external drive at home, a cloud store, and a drive with a relative. Include a clone of this
repository in all three.

## Preferred master formats
| Material | Master | Access copy |
|---|---|---|
| Photographs, letters, maps | TIFF, 600 dpi (small prints and negatives higher) | JPEG or PNG |
| Documents | TIFF or PDF/A | PDF |
| Audio | WAV, 24-bit, 48 or 96 kHz | MP3 |
| Video | Original camera file, plus FFV1/MKV if transferring tape | MP4 |
| Heirlooms | Photographs from several sides, with a scale | JPEG |
| OCR text | UTF-8 text, labelled as uncorrected | - |

Keep originals exactly as received, even when the format is poor.

## Naming
Name masters by artifact ID: `A000123.tif`, `A000123_p02.tif`, `A000123_back.tif`.
The description belongs in the record, so the name never has to change.

## Checksums
Record the SHA-256 of the file at `digital_location`. If the master is elsewhere, put its
path in `original_file_location` and its checksum in `notes`. `validate` rechecks files in
`media/`; recheck external masters yearly.

## Transcription
Exact spelling, line breaks and punctuation. `[illegible]` for unreadable text,
`[word?]` for doubt, `[ ]` for anything you add.

## Yearly
1. Verify checksums and open a sample of files.
2. Run `build`, and store the output and a fresh clone with the backups.
3. Restore something from backup, to prove that it works.
4. Confirm who inherits access to the accounts and drives, and write it down.
