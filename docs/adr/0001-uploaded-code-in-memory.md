# ADR-001: Read uploaded code in memory and keep only the findings

- **Status:** accepted, 25 December 2026; implemented in `loader.py`
- **Requirements:** FR-01, NFR-05 (privacy), NFR-06 (robustness), NFR-11 (upload security)

## Issue

The first design unpacked the archive to a folder and deleted it after 24 hours. Between upload and deletion a second copy of possibly confidential code would lie on the disk, and names inside an archive could point outside the folder.

## Options

| Criterion | A. Unpack to disk, delete after 24 h | B. Read in memory, keep only findings | C. Read in memory, keep the source of every method |
| --- | --- | --- | --- |
| Copies of the code after the analysis (NFR-05) | Full copy for up to 24 h | None | Every method |
| Path traversal in archives (NFR-11) | Must be checked for every entry | Not possible, nothing is written | Not possible |
| Memory | Low | Up to 200 MB by the limit | Up to 200 MB by the limit |
| Code view (FR-09) | Easy | Not possible after the analysis | Easy |
| Cleaning job | Needed | Not needed for code | Not needed for code |

## Decision

Option B. Privacy and upload security are Must requirements; the code view is a Should requirement and is deferred.

## Consequences

- The archive is limited to 50 MB and to 200 MB after unpacking (counted while reading, not taken from the archive header).
- The web framework itself buffers uploads over 1 MB in an unnamed temporary file, which the operating system removes at the end of the request.
- FR-09 will need a new decision: probably the source of the reported methods only, stored with the finding and deleted with it.
