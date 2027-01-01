# Paste these at the top of CHANGELOG.md, and set `version: 1.12.6` in CITATION.cff

## 1.12.6 (2026-12-28)

### Changed
- The note about the digital presence says that new businesses may not appear yet, so a recent building can look emptier than it is.

## 1.12.5 (2026-12-28)

### Changed
- Every poster and web map made with Overture places says that it shows the digital presence of businesses, not every business in the area: in the subtitle of the roses, at the top of the web maps, and in the first note, in bold. Also in What's Downstairs, its rating and What Is Nearby.

## 1.12.4 (2026-12-28)

### Changed
- Roses in Spanish: 141 more category names (doctors_office, party_and_event_planning, pool_billiards...). The examples of the table keep one letter size: a name that does not fit is left out.
- Roses and What's Downstairs: the note says that the places left out for sharing one point are those of the whole city, not of the building.

## 1.12.3 (2026-12-28)

### Changed
- Doors That Open, Doors That Stay: the headline says how many of the apartments not available again may still be there. The column "Balance" is out of the tables (it stays in the CSV): new minus "maybe rented" is not a gain nor a loss.

### Fixed
- The estimates "may still be there" and "may be older" counted also the apartments seen only for a while; now each one is for its own group, and the text says of how many.

## 1.12.2 (2026-12-28)

### Changed
- Doors That Open, Doors That Stay: "not seen again" is now "not available again" (in Spanish, "no volvieron a estar disponibles"). Airbnb shows only what is free on the dates searched, so an apartment that is missing may be rented. The numbers do not change.

## 1.12.1 (2026-12-28)

### Changed
- Many Doors, Many Prices: every neighborhood with a price has its name; before, only those with 50 listings or more. Smaller letters below 50 (`label_from` and `big_label_from`, under `hexagons_bivariate` in `config/poster_map.json`).

## 1.12.0 (2026-12-28)

### Added
- `scripts/poster_recurrence.py`, "Doors That Open, Doors That Stay": which apartments are new, which stay and which are not seen again; by month, on two maps, by price, and in tables by neighborhood and building. Rules in `config/poster_recurrence.json`.
- It measures its own limit: how many of the apartments that existed were found each month, and about how many of those not seen again may still be there.
- Prices are compared with those of the same month, because each month has its own season, length of stay and discount.

# Release notes

A new poster about recurrence: the doors that open, the ones that stay and the ones we did not see again.

# For README.md

    python scripts/poster_recurrence.py             # new, steady and not available again
    python scripts/poster_recurrence.py --lang es
