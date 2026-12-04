# Reference data

`stations.json` and `hospitals.json` were exported from the TypeScript sources
`src/data/stations.ts` / `src/data/hospitals.ts` on 2026-09-03; those files'
headers hold the full provenance (Montgomery County facilities pages, Wikipedia,
RadioReference wiki, OpenStreetMap via Overpass/Nominatim, UMCVFD via Wayback).
Caveats recorded per entry in `notes` (stations 12, 27 and 35 coordinates ±100 m;
`?`-suffixed apparatus appear in only one source).

Hydrants are not shipped in the repo: `bin/import-hydrants` pulls the county's
GIS layer into the `hydrant` table (see `services/hydrants.py`).

`incident_types.csv` is the CONSOLIDATED INCIDENT TYPES tab of the county's *MCFRS Incident
Type and Response Plan Matrix*, a public Google Sheet linked from the MCFRS Quicklinks page
(Wayback copy, 2025; the county's redesigned site no longer has Quicklinks). It is the CSV
export, unchanged:
`https://docs.google.com/spreadsheets/d/1HEMQ15XzLcjDfvdDVfSCr4j0qtDXFILpcpShw3_YGWY/export?format=csv&gid=124621542`,
fetched 2026-12-03 and again 2026-12-04T14:45Z with the same bytes (SHA-256
`3396729e491c2cb48aee653e0ebefaca3911371f3e2cb0808f7ada1acabfc336`). 576 rows, 574 codes
(UPIC and UTECH appear twice), 529 descriptions. Read by `parsers/incident_type.py`.
