# Paste these at the top of CHANGELOG.md, and set `version: 1.10.0` in CITATION.cff

## 1.10.0 (2026-12-28)

### Added
- Roses: the median price of a night under the title, beside the median of the whole city. Fewer than 5 apartments: no price. The posters of the web page have no price (`price.on_web` in `config/poster_roses.yaml`).
- Buildings map: a building far from the rest goes in a small map of its own, with its distance (`far_building` in `config/poster_map.json`: false turns it off).
- Price graphs of the maps and stories: the median is written beside each row, and buildings or neighborhoods with 10 apartments or fewer show one point per apartment (`points_up_to`).
- Many Doors, Many Prices: a line around each neighborhood.
- Roses: about 200 more category names in Spanish; `move` puts a category in another group (pizza delivery is now food and drink).

### Changed
- Price maps: the last colour is "$80 or more" (`last_class_usd` in `config/poster_map.json`), so a few dear places do not fade the rest.
- Many Doors, Many Prices: price limits $45 and $60; names beside their neighborhood, not over it.
- Prices by neighborhood: circles in the colour of the price; short names; a taller graph; each graph has its own price scale when one would be half empty.
- Buildings map: says that the price and the days of work are of the known buildings, and that Alcázar is a complex of low buildings.
- Stories: texts nearer their hexagon, with short lines; the name is written once; notes on which hexagons have a name and what the small black dots are; the background fills the page.
- Neighborhood roses: title "What Blooms in ...", closer map, "colonia" in Spanish.

### Fixed
- A price has the colour of the number that is written: $60 is no longer in $50-60.
- Days of work are those of the price that is written ($63 = 3.4 days).
- Story by building: apartments with no known building and those in a building without a position are counted apart.
- Roses: the lines end on the right slice and do not cross.
- Thousands with a comma in every poster, and more singular texts.

# Release notes

36 fixes from the review of the Spanish posters, and the price of a night in every rose.
