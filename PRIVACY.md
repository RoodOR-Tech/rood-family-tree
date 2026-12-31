# Privacy

This repository is public. Anyone can read it, copy it and search it, and Git history keeps
deleted text. Check every file against this page **before** it is pushed, on any branch.

Public documents are not private just because they arrived through a login. Census pages,
death indexes and published newspapers are public. State their copyright or the database's
terms in `rights`, and keep "private" for the items below.

- **Living people:** only a person record with `living: true` or `unknown` and a neutral
  label. No claims about them. Keep their details outside this repository.
- Treat a person as living unless a death is documented or they were born over 110 years
  ago. Where dates imply that, use `living: presumed_deceased`; a human confirms it.
- Never store Social Security numbers, account details, DNA results, medical information
  about living people, home security details or the exact location of valuables.
- Before connecting an AI service, check whether it may train on your content.
- Check copyright before publishing. Newspaper databases often restrict redistribution
  even when the newspaper itself is out of copyright.
- Exports leave out anyone marked `true` or `unknown`.
- People who died recently have close family living. Leave them out of public pages and the
  dashboard, even though their records may be kept here.
- The reading copy (`family-archive.html`) reproduces every document in full, including
  in-copyright obituaries and one very personal family letter. Share it with family; do not
  post it online.
- If private data is committed, removing the file is not enough. The history has to be
  rewritten, and access reviewed.
