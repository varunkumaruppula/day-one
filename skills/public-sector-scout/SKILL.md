---
name: public-sector-scout
description: Find government consulting tenders that fit an offer and draft the requirements checklist. Use when someone asks about public-sector opportunities, RFPs or tenders on SAM.gov.
argument-hint: [saved SAM.gov response file]
---

# Public-sector opportunity scout

`public_sector_scout(file_path?, live?, days?)` filters opportunities by the NAICS codes
and offer words in `method/tenders.md`, skips small-business set-asides and deadlines too
close to bid, and quotes each notice's requirements as a checklist.

- Live search needs a SAM.gov API key in the `SAM_API_KEY` environment variable. Never
  ask for the key in chat and never write it to a file.
- Without a key, use a saved response file. `examples/tenders/sample_opportunities.json`
  is made up; say so when you use it.

Report each fit with the agency, deadline, days left and checklist. End with: read the
full notice before deciding to bid.
