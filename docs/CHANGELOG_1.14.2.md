# Paste these at the top of CHANGELOG.md, and set `version: 1.14.2` in CITATION.cff

## 1.14.2 (2026-12-29)

### Changed
- Every poster with Airbnb listings names Airbnb in its sources, with the months: before, it was only in the notes. OpenStreetMap and Overture stay in the posters that use them.

## 1.14.1 (2026-12-29)

### Changed
- Both roses say under the title that distances are in a straight line, and that by street, and with the hills, it is farther and takes longer. Before, it was only in the notes at the bottom.

## 1.14.0 (2026-12-29)

### Added
- `scripts/poster_petals.py --bivariate`, "How Near, How Many, How Much": the rose in rings of real kilometres. Each piece is one direction and one distance; its colour joins the number of apartments and the median price, with the nine colours of Many Doors, Many Prices. Limits in `rings`, in `config/poster_petals.json`. A CSV with every piece.

## 1.13.1 (2026-12-29)

### Changed
- Airbnb Around...: each building has its distance in a straight line beside its name, and a black square in its real place. Before, a petal that ended at 1 km on the scale looked as if the building were there; the length of a petal is only the number of apartments.
- What's Downstairs and Everything You Need, on Foot: a note says that distances follow the streets for cars, without stairs or footbridges, so a walk can be shorter.

## 1.13.0 (2026-12-29)

### Added
- `scripts/poster_on_foot.py`, "Everything You Need, on Foot": is there at least one supermarket, pharmacy, café... within 800 m of each building? Yes, no, or still to be checked; in alphabetical order, not a ranking. What was not found goes to `catalogs/on_foot_check_<city>.csv` for a person to answer, with the places of low confidence as hints. Settings in `config/on_foot.yaml`.
- `config/malls.yaml`: malls with the number of stores in their own directory, its link and the date. What's Downstairs draws them as yellow diamonds, apart from the table.

### Changed
- What's Downstairs: the buildings are in alphabetical order; the notes say that coverage changes from one area to another, and that only places with a confidence of 0.5 or more count. A 0 is grey, no longer red.
- What's Downstairs: the column of banks is out. Of 45 banks and cooperatives in the directories of three malls, Overture clearly has one.
- Where Guests Feel at Home: the subtitle says "with 3 or more reviews".
- `make_posters.py` and the README no longer make two posters (`held` in `config/gallery.json`): Everything Within Reach, because it ranks buildings with uneven data, and Doors That Open, Doors That Stay, because the area searched changed during 2026. Each one still works with its own command.

### Fixed
- Plaza Miraflores is drawn where its stores are, not at its pin in Overture, 130 m or more away. Also in the roses.
- Internet cafés no longer count as coffee (ZonaLight).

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

A rose with real distances, number and price together. The malls appear with the number of stores in their own directory, and a new yes-or-no poster, Everything You Need, on Foot, takes the place of the rating.

# For README.md

    python scripts/poster_petals.py --focus Multiplaza --bivariate
    python scripts/run_downstairs.py                # first
    python scripts/poster_on_foot.py                # yes or no; what is missing goes to catalogs/on_foot_check_TGU.csv
    python scripts/poster_on_foot.py --lang es
