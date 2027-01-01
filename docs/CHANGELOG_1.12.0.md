# Paste these at the top of CHANGELOG.md, and set `version: 1.12.0` in CITATION.cff

## 1.12.0 (2026-12-28)

### Added
- `scripts/poster_recurrence.py`, "Doors That Open, Doors That Stay": which apartments are new, which stay and which are not seen again; by month, on two maps, by price, and in tables by neighborhood and building. Rules in `config/poster_recurrence.json`.
- It measures its own limit: how many of the apartments that existed were found each month, and about how many of those not seen again may still be there.
- Prices are compared with those of the same month, because each month has its own season, length of stay and discount.

# Release notes

A new poster about recurrence: the doors that open, the ones that stay and the ones we did not see again.

# For README.md

    python scripts/poster_recurrence.py             # new, steady and not seen again
    python scripts/poster_recurrence.py --lang es
