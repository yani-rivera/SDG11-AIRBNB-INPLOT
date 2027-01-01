# Paste each part into its file

## For CHANGELOG.md

## 1.8.0 (2026-12-28)
### Changed
- `--by building` counts the places in the building and those within 400 m along the streets, kept apart in the poster, the page and the tables (`in_building`, `nearby`). A place in the building is not counted again as nearby.
- Only in the building: `--by inside`. Only within 400 m: `--by around`.
### Fixed
- Web page by building: the petals keep the same size on the screen at any zoom, so they do not cover the neighbors; the names are below the building.

## 1.7.0 (2026-12-28)
### Added
- `scripts/poster_roses.py`: one poster per building ("What Blooms Inside") or per neighborhood, with a wheel of the Overture categories of the places in it, a small map and a table. `--by building|neighborhood|both|around`, `--only`, `--lang es`, `--city`.
- `--web`: a page for each, in English and Spanish, in `docs/roses/` and `docs/roses_neighborhoods/`. It is not written if it has listing numbers, prices, links to listings, or folders of the computer.
- `scripts/get_footprints.py`: the outlines of the buildings, from Overture Maps. Needs `pip install overturemaps`.
- Settings in `config/poster_roses.yaml`, Spanish names in `config/languages/roses_es.yaml`.
### Unchanged
- No file that existed in 1.4.3 or 1.5.0 changes. (1.6.0 was a draft that counted 400 m around each building; that is now `--by around`.)

## For RELEASE_NOTES.md

# SDG11-AIRBNB-INPLOT 1.8.0
Each building has its own poster of the places in it and within 400 m along the streets, each neighborhood one of the places in it, and two linked pages bring them together. A place counts in a building when its point is inside the outline or within 5 m of the wall. The points come from data providers and do not say the floor.

## For the table of posters in README.md

| `python scripts/get_footprints.py` | Once per city: the outlines of the buildings |
| `python scripts/poster_roses.py` | What Blooms Inside and Around: one poster per building |
| `python scripts/poster_roses.py --by neighborhood` | One poster per neighborhood |
| `python scripts/poster_roses.py --by both --web` | All of them, and the two web pages |
