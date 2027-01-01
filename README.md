# SDG11-AIRBNB-INPLOT

**Posters and maps of the Airbnb listings of Tegucigalpa, Honduras: how many there are, where, and what a night costs.** Ready for other cities, starting with San Pedro Sula.

Yanira A Rivera · ORCID [0000-0003-3309-5256](https://orcid.org/0000-0003-3309-5256)

[Posters](#posters) · [Start here](#start-here) · [Reading the numbers](#reading-the-numbers) · [Settings](#settings) · [Another city](#another-city) · [If something fails](#if-something-fails) · [Privacy](#privacy) · [How to cite](#how-to-cite) · [License](#license)

## Posters
[![The City a Guest Is Shown: nine posters](docs/images/sampler.png)](docs/images/sampler.png)

Every poster and chart is also made in Spanish with `--lang es`. Click on a picture to see it larger.

<!-- gallery: written by scripts/make_gallery.py -->

### What a night costs

#### A Night in Tegucigalpa

What does an apartment cost in each neighborhood, and what do its hosts say about it?

**How to read it.** One hexagon is one neighborhood. Bigger = more apartments; colour and number = median price of a night. The boxplots show how much prices vary inside each one.

```
python scripts/poster_story.py
```

[![A Night in Tegucigalpa](docs/images/story.png)](docs/images/story.png)

#### A Night in the Buildings of Tegucigalpa

The same question, building by building.

**How to read it.** One hexagon is one building. A dashed edge = it is placed only by its neighborhood, not at its exact position.

```
python scripts/poster_story.py --by-building
```

[![A Night in the Buildings of Tegucigalpa](docs/images/story_buildings.png)](docs/images/story_buildings.png)

#### Prices by neighborhood

Where are the prices higher and lower? The panels are chosen in the config: maps, boxplots, bars or the trend by month.

**How to read it.** Darker neighborhood = higher median price. Bigger circle = more listings. The numbers match the graph.

```
python scripts/poster_map.py
```

[![Prices by neighborhood](docs/images/map_panels.png)](docs/images/map_panels.png)

#### The Buildings Where Tegucigalpa Welcomes Its Guests

Which buildings have most apartments, and what do they ask?

**How to read it.** One circle is one building. Its number matches its row in the boxplots.

```
python scripts/poster_map.py --by-building
```

[![The Buildings Where Tegucigalpa Welcomes Its Guests](docs/images/map_buildings.png)](docs/images/map_buildings.png)

### How many, and where

#### Where the City Opens Its Doors

Where are the listings of every kind?

**How to read it.** Stronger colour = more listings. Every hexagon shows the total of its neighborhood, not of that exact spot.

```
python scripts/poster_map.py --hexagons
```

[![Where the City Opens Its Doors](docs/images/hexagons.png)](docs/images/hexagons.png)

#### Many Doors, Many Prices

Are the neighborhoods with most apartments also the most expensive?

**How to read it.** Darker = more listings. Green = lower price, purple = middle, orange = higher.

```
python scripts/poster_map.py --hexagons --bivariate
```

[![Many Doors, Many Prices](docs/images/bivariate.png)](docs/images/bivariate.png)

#### The Skyline of a Night in Tegucigalpa

The city as a skyline of prices.

**How to read it.** Height and number on top = median price of a night; each line on a column = $10. Colour = number of listings.

```
python scripts/poster_map.py --hexagons --3d
```

[![The Skyline of a Night in Tegucigalpa](docs/images/skyline_price.png)](docs/images/skyline_price.png)

#### The Towers of Welcome

The same skyline the other way round: here the height is how many apartments there are.

**How to read it.** Height = number of listings; each line on a column = 25. Colour = median price. Numbers on top: listings · price.

```
python scripts/poster_map.py --hexagons --3d --swap
```

[![The Towers of Welcome](docs/images/skyline_listings.png)](docs/images/skyline_listings.png)

#### Every Door in Tegucigalpa

Apartments, houses, rooms and hotels, side by side.

**How to read it.** Bigger hexagon = more listings, on the same scale in every map. Colour = median price.

```
python scripts/poster_types.py
```

[![Every Door in Tegucigalpa](docs/images/types.png)](docs/images/types.png)

#### How Much Room for a Night

Apartments by number of bedrooms, so that prices are compared between homes of the same size.

**How to read it.** As in the poster above, with one map for each number of bedrooms.

```
python scripts/poster_types.py --beds
```

[![How Much Room for a Night](docs/images/beds.png)](docs/images/beds.png)

### What is around

#### Airbnb Around Multiplaza

In which direction are the apartments from one place, and does a night cost more when it is closer?

**How to read it.** Longer petal = more apartments in that direction, not farther away. A dotted line joins each petal to its number, price and main buildings.

```
python scripts/poster_petals.py --focus Multiplaza
```

[![Airbnb Around Multiplaza](docs/images/petals_multiplaza.png)](docs/images/petals_multiplaza.png)

#### How Near, How Many, How Much: Airbnb Around Multiplaza

How many apartments are there at each distance and direction, and what do they ask?

**How to read it.** Each piece is one direction and one distance. Darker = more apartments; green = lower price, purple = middle, orange = higher. A bigger piece is more land, not more apartments.

```
python scripts/poster_petals.py --focus Multiplaza --bivariate
```

[![How Near, How Many, How Much: Airbnb Around Multiplaza](docs/images/rings_multiplaza.png)](docs/images/rings_multiplaza.png)

#### Airbnb Around the US Embassy

The same flower, seen from the US Embassy.

**How to read it.** As above. Any place of config/poster_petals.json can be the centre.

```
python scripts/poster_petals.py --focus "US Embassy"
```

[![Airbnb Around the US Embassy](docs/images/petals_embassy.png)](docs/images/petals_embassy.png)

#### Where the City Comes Alive

How many places to eat, shop and get care are there around the apartments?

**How to read it.** Darker hexagon = more places with a digital presence (Overture Maps), not every business. Black square = a building with apartments. The table counts the places less than 800 m away, in a straight line.

```
python scripts/poster_attractors.py
```

[![Where the City Comes Alive](docs/images/attractors.png)](docs/images/attractors.png)

#### Ripples Between the Towers

How close are the towers to each other?

**How to read it.** Each building sends out rings. Where the rings of two buildings cross, they are near. Dashed = approximate position.

```
python scripts/poster_map.py --by-building --waves
```

[![Ripples Between the Towers](docs/images/ripples.png)](docs/images/ripples.png)

### What hosts say, and what guests think

#### Sweet Talk: What Hosts Promise

Which words do hosts use in their titles: a place nearby, something the home has, or a sweet word?

**How to read it.** Colour on the map = the kind of promise each neighborhood makes most. The table says how many in 100 apartments make each one.

```
python scripts/poster_lures.py
```

[![Sweet Talk: What Hosts Promise](docs/images/lures.png)](docs/images/lures.png)

#### Where Guests Feel at Home

How do guests rate each neighborhood and each building, and does a higher price come with a better rating?

**How to read it.** Darker green = better median rating. Most ratings are high, so small differences mean little.

```
python scripts/poster_ratings.py
```

[![Where Guests Feel at Home](docs/images/ratings.png)](docs/images/ratings.png)

### What is within reach

#### What's Downstairs

What can a guest reach on foot from each building?

**How to read it.** Dark purple streets = up to 400 m; light purple = up to 800 m, along the streets. The table counts the places within 800 m, and the last row is an ordinary street of the city. Stars are landmarks and yellow diamonds are malls, with the stores of their own directory: they are not counted.

```
python scripts/run_downstairs.py
```

[![What's Downstairs](docs/images/downstairs.png)](docs/images/downstairs.png)

#### Everything You Need, on Foot

Is there a supermarket, a pharmacy or a café within a 10-minute walk of each building? Run it after What's Downstairs.

**How to read it.** A tick = there is at least one. A line = none, checked by a person. A question mark = not found yet. The buildings are in alphabetical order: it is not a ranking.

```
python scripts/poster_on_foot.py
```

[![Everything You Need, on Foot](docs/images/on_foot.png)](docs/images/on_foot.png)

### Month by month

#### Prices by month and neighborhood

How much do prices vary inside each neighborhood, and do they change with the months?

**How to read it.** Box = middle half of the listings; black line = median; n = listings. With --by building, --by bedrooms or --by building_x_bedrooms, one panel for each of those.

```
python scripts/chart_uid_box.py
```

[![Prices by month and neighborhood](docs/images/box_neighborhoods.png)](docs/images/box_neighborhoods.png)

#### The typical night, neighborhood by neighborhood

Is a neighborhood above or below the rest of the city?

**How to read it.** Blue = its median price that month; dashed grey = the middle neighborhood of the city. Small numbers = listings behind each point: with few, the line moves easily.

```
python scripts/chart_uid_series.py
```

[![The typical night, neighborhood by neighborhood](docs/images/series_neighborhoods.png)](docs/images/series_neighborhoods.png)

#### Prices across neighborhoods, by type

How different are the neighborhoods from each other, for each type of home?

**How to read it.** Each box is made of neighborhoods, not of listings. Blue or orange = a month lower or higher than usual.

```
python scripts/chart_box_type_month.py
```

[![Prices across neighborhoods, by type](docs/images/box_types.png)](docs/images/box_types.png)

<!-- end of the gallery -->

## How it works

This is the public side, and it only draws. The listings are gathered, cleaned and matched in **SDG11-TGU-AIRBNB**, which exports a small set of tables. The posters read the listings only from there.

**SDG11-TGU-AIRBNB and its tables are not public,** because they have one row per listing. So you can see and reuse the posters, and read how each one was made, but to run the scripts you need your own tables.

```
SDG11-TGU-AIRBNB                              SDG11-AIRBNB-INPLOT
gather → clean → review → match               data/input/TGU/  →  posters
          scripts/export_inplot.py   →
```

## Start here

These steps are for whoever has the tables of the Airbnb project. Keep the two projects side by side in the same folder.

**1. The environment**

```
conda env create -f environment.yml
conda activate inplot
```

The `abnb` environment of the Airbnb project works too.

**2. The tables**, from the Airbnb project

```
cd SDG11-TGU-AIRBNB
python scripts/export_inplot.py
```

**3. Your settings**, only the first time

```
cd ../SDG11-AIRBNB-INPLOT
python scripts/setup_from_airbnb.py
```

It copies the style, logo, wages and landmarks, and points to the map layers.

**4. A poster**

```
python scripts/poster_story.py
```

It goes to the output folder of `config/poster_map.json`, with its tables (CSV), its layers (GeoPackage) and a record of how it was made (`_provenance.json`).

**All of them at once**, with their pictures in this page:

```
python scripts/make_gallery.py
```

### What is within reach

These two also need the streets of **SDG9-HND-NETWORKS**, beside this project, and run in this order:

```
python scripts/poster_ratings.py      # the prices of the rating come from here
python scripts/run_downstairs.py
python scripts/rate.py
```

They go to `output/downstairs/<date_time>/`. The landmarks on the map are names only: write them in `config/downstairs.yaml`, with a position, a name of the Overture places, or a name of `catalogs/focus_points.csv`. A mall is not a column of the table, but its restaurants, pharmacies and banks count when they are within 800 m along the streets. `downstairs_TGU_landmarks.csv` has the distance from every building to every landmark.

### Charts by month

They go to `output/charts/TGU/`. No price of fewer than 5 listings is shown. `--private` shows them all, for yourself: those files end in `_private`.

```
python scripts/chart_uid_box.py --by building
```

### Options for the posters

| Option | What it does |
|---|---|
| `--lang es` | In Spanish |
| `--months 2026_08 2026_09` | Only these months |
| `--city SPS` | Another city |

`poster_map.py`, `poster_story.py`, `poster_types.py` and `poster_petals.py` also take `--palette source:name`. Run any script with `--help` for the rest.

## Reading the numbers

- **They are asking prices, not bookings.** A listing on the page is an offer; it does not say that somebody stayed there.
- **They are the listings that were gathered, not all that exist.** They were gathered by hand, about once a month in 2026, with searches on different days and for different dates and lengths of stay. They show what a guest was offered, and not the whole market.
- **One value per listing:** the median of its nightly prices over the months. The price of a neighborhood or building is the median of its listings.
- **Places with fewer than 5 listings** (`min_listings`) keep their count, and their price is not shown.
- **Not every listing has a known neighborhood or building.** Each poster says how many are missing.
- **Distances are straight lines,** except in What's Downstairs and its rating, where they follow the streets. None is a travel time. Near does not mean easy to walk.
- **The places around are those with a digital presence.** They come from Overture Maps. A new or a small business may not be there yet, so the counts are not all the businesses of an area.
- **A difference is not a cause.** Closer apartments can also be newer, or bigger.

## Settings

| | |
|---|---|
| `config/poster_map.json` | Shared by all the posters: map layers, style, months, signature. Made by the setup script |
| `config/poster_*.json` | Texts and settings of each poster |
| `config/downstairs.yaml`, `config/rating.yaml` | What is counted within reach, the landmarks, and the weights of the rating |
| `config/chart_*.json` | The charts by month |
| `config/languages/es.json` | The Spanish texts |
| `config/places.json` | The city and country above the title |
| `config/gallery.json` | The posters of this page and their texts |
| `catalogs/focus_points.csv` | Landmarks and their positions. `scripts/find_attractors.py` proposes them |
| `data/places/` | Overture places, from SDG11-HND-CITY-PLACES |

**Corrected in the Airbnb project, never here:** names of buildings and neighborhoods, building positions (`building_points.csv`) and exclusions. Then export again.

```
scripts/    one script per poster, and the tools
inplot/     the code they share
config/     settings and texts
catalogs/   landmarks and palettes
data/       the exported tables and the Overture places (not in the repository)
docs/       the pictures of this page
output/, tables/    the posters and charts (not in the repository)
```

## Another city

1. In the Airbnb project: `python scripts/export_inplot.py --city SPS`
2. In `config/poster_map.json`, add its map layer:

```
"cities": {
  "SPS": {"gis": {"folder": "...", "file": "...", "join_column": "SDG11UID", "source": "..."}}
}
```

3. Check that the city is in `config/places.json`.
4. For What's Downstairs, add its streets, study area and landmarks to `cities` in `config/downstairs.yaml`.
5. Add its landmarks to `places` in `config/poster_petals.json`, and its texts to `boxes` in `config/poster_story.json`. A text about a place that the city does not have is left out, with a warning.

## If something fails

| Message | What to do |
|---|---|
| `no exported tables in ...` | Run `export_inplot.py` in the Airbnb project |
| `... was changed after the export` | Export again; the tables are not edited by hand |
| `GIS file not found` | Check `gis.folder` in `config/poster_map.json`. On an external disk, connect it |
| `has no map for SPS` | Add the map layer of that city, as above |
| `has no position yet` | `python scripts/poster_petals.py --find`, then check the place in `catalogs/focus_points.csv` |
| `network not found` | SDG9-HND-NETWORKS must be beside this project, or change its path in `config/downstairs.yaml` |
| `no prices: ... is not there` | Run `poster_ratings.py`, then `rate.py` again |
| `poster_map.json is not here yet` | Run `setup_from_airbnb.py`, once |
| `ModuleNotFoundError` | Activate the environment: `conda activate inplot` or `conda activate abnb` |

**Are the numbers the same as in the Airbnb project?** Make the same ones in both, and run `python scripts/compare_with_airbnb.py`. Two charts change on purpose: see `CHANGELOG.md`, 1.3.0.

## Privacy

`data/input/` has one row per listing. It is for your computer, not to publish, and `.gitignore` keeps it out of the repository. The titles of the listings are not exported, only which promises each one makes. The posters and their tables show neighborhoods and buildings, never a single listing. The charts by month show single prices only with `--private`: do not publish those.

**Before publishing**, run `python scripts/check_public.py`. It looks for listing numbers, tables of listings and folders of your computer in what would go to the repository.

## Sources

- Listings: gathered by hand from the search results of Airbnb. They are not published, listing by listing.
- Neighborhoods: AMDC, 2024.
- Streets: © OpenStreetMap contributors, via SDG9-HND-NETWORKS.
- Places: [Overture Maps](https://overturemaps.org). Each poster names its release.
- Positions found with `--find`: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, ODbL.

This project is not connected to Airbnb.

## How to cite

> Rivera, Yanira A (2027). SDG11-AIRBNB-INPLOT, version 1.14.5.

See `CITATION.cff`. For one poster, use the line at its foot.

## License

- **Code:** MIT, in `LICENSE`.
- **Posters:** CC BY 4.0, in `LICENSE-POSTERS.md`. Share and adapt them, giving credit.
- The data of others and the author's logo are not covered.

Changes: `CHANGELOG.md`. What is new: `RELEASE_NOTES.md`.
