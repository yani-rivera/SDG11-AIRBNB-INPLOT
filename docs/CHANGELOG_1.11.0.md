# Paste these at the top of CHANGELOG.md, and set `version: 1.11.0` in CITATION.cff

## 1.11.0 (2026-12-28)

### Added
- `scripts/open_maps.py`: opens the web maps through a small server that only this computer can reach. Safari does not let a page opened as a file go to another folder.
- `scripts/building_outlines.py`: says which buildings have a good outline, and makes `catalogs/building_outlines_<city>.gpkg`, where the missing ones are drawn in QGIS. These come before those of Overture, and the sources credit them.

### Fixed
- Roses by building: a building whose outline is not known used the nearest one, up to 25 m away, and could show 0 places inside. Now it says that its outline is not known, and its places count with the nearby ones. An outline must be under the position of the building, or 3 m from it (`find_m`), and have 150 m² or more (`min_outline_m2`).

# Release notes

The web maps open with one command, and a building without a known outline no longer shows a false 0.

# For README.md

    python scripts/poster_roses.py --by both --web   # make both web maps
    python scripts/open_maps.py                      # open them (Ctrl + C stops)
    python scripts/building_outlines.py              # which buildings need an outline
