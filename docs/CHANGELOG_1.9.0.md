# Paste these at the top of CHANGELOG.md, and set `version: 1.9.0` in CITATION.cff

## 1.9.0 (2026-12-28)

### Added
- `scripts/make_posters.py`: every poster and chart, in one folder for each language (`output/posters/<city>/en`, `/es`), with an `index.csv` of the command behind each file. Options: `--lang`, `--only`, `--city`, `--out`, `--list`.
- `scripts/shared_points.py`: lists the points where many places share one exact position, with a link to look at each. Real malls go to `keep_points` in `config/downstairs.yaml`, and count in every poster with places.
- Petals: `--without NAME…` leaves out neighborhoods or buildings, to compare. The poster and its provenance say what was left out, and the file has its own name.
- Bedrooms and types: names of the largest neighborhoods on the bedroom maps (`names_per_map`).

### Changed
- Ripples: one point per apartment, instead of a box, in buildings with 10 apartments or fewer. A price above the graph is written with an arrow.
- Sweet Talk: a neighborhood takes a colour only if 3 apartments or more make its top promise (`min_promise`); ties are named in the notes.
- Petals: says "closeness is not the lure" when fewer than 5 in 100 titles nearby name the place (`lure_from`); clearer sentence about chance.
- Monthly chart by neighborhood: median instead of mean.
- Ratings: "fewer than 3 reviews" instead of "no rating yet"; every price group has its own shade.
- Attractors: a note says that each column is its own median.
- US Embassy: the same point in every poster (Wikipedia, 14.10306, -87.19). When `catalogs/focus_points.csv` has it with `checked` = yes, What's Downstairs uses that one.

### Fixed
- Petals: the differences are those of the medians shown on the graph.
- Ratings: the number shown decides the colour (4.95 is no longer in the group below).
- Attractors: the legend has the same colours as the map.
- Singular texts ("1 apartment", "1 building") and Spanish texts: "versión", "veces el largo de la caja", "la mitad central de los precios", "puntos al azar", "y otros".
- Table notes of bedrooms and types: darker = a larger share of that neighborhood's apartments.

## 1.8.1 and 1.8.0 (included here)
- Monthly chart by neighborhood: number of listings behind each point; no point below the minimum.
- What Blooms Inside and Around: places inside each building and within 400 m along the streets, and by neighborhood (`scripts/poster_roses.py`), with a web page.

# Release notes

Every poster in one command, with a folder for each language, and 21 fixes from the review of the full year.

# For README.md

    python scripts/make_posters.py             # every poster, in output/posters/<city>/en and /es
    python scripts/make_posters.py --lang es   # only Spanish
    python scripts/shared_points.py            # real malls that the posters leave out
    python scripts/poster_petals.py --focus Multiplaza --without "La Era"
