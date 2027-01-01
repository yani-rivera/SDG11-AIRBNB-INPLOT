# SDG11-AIRBNB-INPLOT

**Posters and maps of the Airbnb listings of Tegucigalpa, Honduras: how many there are, where, and what a night costs.** It can be used for any other city.

Yanira A Rivera · ORCID [0000-0003-3309-5256](https://orcid.org/0000-0003-3309-5256)

[Posters](#posters) · [Start here](#start-here) · [Reading the numbers](#reading-the-numbers) · [Settings](#settings) · [Another city](#another-city) · [If something fails](#if-something-fails) · [Privacy](#privacy) · [How to cite](#how-to-cite) · [License](#license)

## Posters

Nine of the posters, in one sheet. Click on it to see it larger. The table says what each poster answers and how to make it; with `--lang es`, in Spanish.

<!-- gallery: written by scripts/make_gallery.py -->

[![The City a Guest Is Shown: 9 posters](docs/images/sampler.png)](docs/images/sampler.png)

| Poster | What it answers | Command |
|---|---|---|
| A Night in Tegucigalpa | What does an apartment cost in each neighborhood, and what do its hosts say about it? | `python scripts/poster_story.py` |
| A Night in the Buildings of Tegucigalpa | The same question, building by building. | `python scripts/poster_story.py --by-building` |
| Prices by neighborhood | Where are the prices higher and lower? The panels are chosen in the config: maps, boxplots, bars or the trend by month. | `python scripts/poster_map.py` |
| The Buildings Where Tegucigalpa Welcomes Its Guests | Which buildings have most apartments, and what do they ask? | `python scripts/poster_map.py --by-building` |
| Where the City Opens Its Doors | Where are the listings of every kind? | `python scripts/poster_map.py --hexagons` |
| Many Doors, Many Prices | Are the neighborhoods with most apartments also the most expensive? | `python scripts/poster_map.py --hexagons --bivariate` |
| The Skyline of a Night in Tegucigalpa | The city as a skyline of prices. | `python scripts/poster_map.py --hexagons --3d` |
| The Towers of Welcome | The same skyline the other way round: here the height is how many apartments there are. | `python scripts/poster_map.py --hexagons --3d --swap` |
| Every Door in Tegucigalpa | Apartments, houses, rooms and hotels, side by side. | `python scripts/poster_types.py` |
| How Much Room for a Night | Apartments by number of bedrooms, so that prices are compared between homes of the same size. | `python scripts/poster_types.py --beds` |
| Airbnb Around Multiplaza | In which direction are the apartments from one place, and does a night cost more when it is closer? | `python scripts/poster_petals.py --focus Multiplaza` |
| How Near, How Many, How Much: Airbnb Around Multiplaza | How many apartments are there at each distance and direction, and what do they ask? | `python scripts/poster_petals.py --focus Multiplaza --bivariate` |
| Airbnb Around the US Embassy | The same flower, seen from the US Embassy. | `python scripts/poster_petals.py --focus "US Embassy"` |
| Where the City Comes Alive | How many places to eat, shop and get care are there around the apartments? | `python scripts/poster_attractors.py` |
| Ripples Between the Towers | How close are the towers to each other? | `python scripts/poster_map.py --by-building --waves` |
| Sweet Talk: What Hosts Promise | Which words do hosts use in their titles: a place nearby, something the home has, or a sweet word? | `python scripts/poster_lures.py` |
| What's Downstairs | What can a guest reach on foot from each building? | `python scripts/run_downstairs.py` |
| Everything You Need, on Foot | Is there a supermarket, a pharmacy or a café within a 10-minute walk of each building? Run it after What's Downstairs. | `python scripts/poster_on_foot.py` |
| Prices by month and neighborhood | How much do prices vary inside each neighborhood, and do they change with the months? | `python scripts/chart_uid_box.py` |
| The typical night, neighborhood by neighborhood | Is a neighborhood above or below the rest of the city? | `python scripts/chart_uid_series.py` |
| Prices across neighborhoods, by type | How different are the neighborhoods from each other, for each type of home? | `python scripts/chart_box_type_month.py` |

<!-- end of the gallery -->

## How it works

This is the public side, and it only draws. The listings are gathered, cleaned and matched in **SDG11-TGU-AIRBNB**, which exports a small set of tables. The posters read the listings only from there.

**SDG11-TGU-AIRBNB and its tables are not public,** because they have one row per listing. So you can read how each poster was made, but to run the scripts you need your own tables. [data_templates/README.md](data_templates/README.md) describes each one, and what we expect from it.

The totals and medians, by building and by neighborhood, are a separate data set, made with `scripts/export_public_data.py`.

```
SDG11-TGU-AIRBNB                              SDG11-AIRBNB-INPLOT
gather → clean → review → match               data/input/TGU/  →  posters
          scripts/export_inplot.py   →
```

## Start here

Steps 2 and 3 have two ways: with the Airbnb project beside this one, in the same folder, or with your own tables.

**1. The environment**

```
conda env create -f environment.yml
conda activate inplot
```

The `abnb` environment of the Airbnb project works too.

**2. The tables**

With the Airbnb project:

```
cd SDG11-TGU-AIRBNB
python scripts/export_inplot.py
cd ../SDG11-AIRBNB-INPLOT
```

Without it, make your own in `data/input/<city>/`, as [data_templates/README.md](data_templates/README.md) explains.

**3. Your settings**, only the first time

With the Airbnb project, this copies the style, logo, wages and landmarks, and points to the map layers:

```
python scripts/setup_from_airbnb.py
```

Without it, start from the templates, and write in `config/` your name, your map layers and your places. It never replaces a file that is already there:

```
python scripts/start_config.py
```

**4. A poster**

```
python scripts/poster_story.py
```

It goes to the output folder of `config/poster_map.json`, with its tables (CSV), its layers (GeoPackage) and a record of how it was made (`_provenance.json`).

**All of them at once**, in one folder for each language, with a list of the command behind each file:

```
python scripts/make_posters.py
```

**The sheet of this page** is made with these two, in this order. Which posters it has is in `config/sampler.json`:

```
python scripts/make_gallery.py
python scripts/make_sampler.py
```

### What is within reach

These two also need the streets of **SDG9-HND-NETWORKS**, beside this project, and run in this order:

```
python scripts/poster_ratings.py      # the prices of the rating come from here
python scripts/run_downstairs.py
python scripts/rate.py
```

They go to `output/downstairs/<date_time>/`. The landmarks on the map are names only: write them in `config/downstairs.yaml`, with a position, a name of the Overture places, or a name of `catalogs/focus_points.csv`. A mall is not a column of the table, but its restaurants, pharmacies and banks count when they are within 800 m along the streets. `downstairs_TGU_landmarks.csv` has the distance from every building to every landmark.

### The roses: what is in and around each building and neighborhood

```
python scripts/get_footprints.py                 # once: the outlines of the buildings
python scripts/poster_roses.py --by both
python scripts/poster_roses.py --by both --web   # a page for each, in docs/roses/ and docs/roses_neighborhoods/
python scripts/open_maps.py                      # to see the pages on this computer
```

A wheel with the kinds of places that have a digital presence there, a small map and a table. Settings in `config/poster_roses.yaml`.

### Two posters that are not in the table

*Everything Within Reach* ranks buildings with uneven data, and *Doors That Open, Doors That Stay* compares months in which the area searched changed. Both still work with their own commands (`rate.py`, `poster_recurrence.py`), and their limits are in `CHANGELOG.md`.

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
| `--city XYZ` | Another city |

`poster_map.py`, `poster_story.py`, `poster_types.py` and `poster_petals.py` also take `--palette source:name`. Run any script with `--help` for the rest.

## Reading the numbers

- **They are asking prices, not bookings.** A listing on the page is an offer; it does not say that somebody stayed there.
- **They are the listings that were gathered, not all that exist.** They were gathered by hand, about once a month in 2026, with searches on different days and for different dates and lengths of stay. They show what a guest was offered, and not the whole market.
- **One value per listing:** the median of its nightly prices over the months. The price of a neighborhood or building is the median of its listings.
- **Places with fewer than 5 listings** (`min_listings`) keep their count, and their price is not shown.
- **Not every listing has a known neighborhood or building.** Each poster says how many are missing.
- **Distances are straight lines,** except in What's Downstairs, its rating and Everything You Need, on Foot, where they follow the streets for cars, without stairs or footbridges. None is a travel time. Near does not mean easy to walk.
- **The places around are those with a digital presence.** They come from Overture Maps. A new or a small business may not be there yet, so the counts are not all the businesses of an area.
- **A difference is not a cause.** Closer apartments can also be newer, or bigger.

## Settings

`config/` is only on your computer. The repository has `config_templates/`, with an example of every file.

| | |
|---|---|
| `config/poster_map.json` | Shared by all the posters: map layers, style, months, signature. Made by the setup script |
| `config/poster_*.json` | Texts and settings of each poster |
| `config/poster_roses.yaml`, `config/on_foot.yaml`, `config/malls.yaml` | The roses, the places within a walk, and the malls with the number of stores in their own directory |
| `config/downstairs.yaml`, `config/rating.yaml` | What is counted within reach, the landmarks, and the weights of the rating |
| `config/chart_*.json` | The charts by month |
| `config/languages/es.json` | The Spanish texts |
| `config/places.json` | The city and country above the title |
| `config/gallery.json`, `config/sampler.json` | The posters and their texts, and the sheet of this page |
| `config/public_data.json` | The public tables: from how many listings a price is shown |
| `catalogs/` | What a person makes or checks: landmarks, answers, outlines and colours. See [catalogs/README.md](catalogs/README.md) |
| `data/places/` | Overture places, from SDG11-HND-CITY-PLACES |

**Corrected in the Airbnb project, never here:** names of buildings and neighborhoods, building positions (`building_points.csv`) and exclusions. Then export again.

```
scripts/            one script per poster, and the tools
inplot/             the code they share
config_templates/   an example of every settings file, to start from
config/             your settings (not in the repository)
catalogs/           what a person makes or checks
data_templates/     what each table is, and what we expect from it
data/               the tables and the Overture places (not in the repository)
docs/images/        the sheet of this page
output/, tables/    the posters and charts (not in the repository)
```

## Another city

`XYZ` is the code that you choose for your city.

1. Its tables, in `data/input/XYZ/`. With the Airbnb project: `python scripts/export_inplot.py --city XYZ`
2. In `config/poster_map.json`, add its map layer:

```
"cities": {
  "XYZ": {"gis": {"folder": "...", "file": "...", "join_column": "SDG11UID", "source": "..."}}
}
```

3. Check that the city is in `config/places.json`.
4. For What's Downstairs, add its streets, study area and landmarks to `cities` in `config/downstairs.yaml`.
5. Add its landmarks to `places` in `config/poster_petals.json`, and its texts to `boxes` in `config/poster_story.json`. A text about a place that the city does not have is left out, with a warning.

## If something fails

| Message | What to do |
|---|---|
| `no exported tables in ...` | Run `export_inplot.py` in the Airbnb project, or make your own tables |
| `... was changed after the export` | Export again; the tables are not edited by hand |
| `GIS file not found` | Check `gis.folder` in `config/poster_map.json`. On an external disk, connect it |
| `has no map for XYZ` | Add the map layer of that city, as above |
| `has no position yet` | `python scripts/poster_petals.py --find`, then check the place in `catalogs/focus_points.csv` |
| `network not found` | SDG9-HND-NETWORKS must be beside this project, or change its path in `config/downstairs.yaml` |
| `no prices: ... is not there` | Run `poster_ratings.py`, then `rate.py` again |
| `poster_map.json is not here yet` | Run `setup_from_airbnb.py` or `start_config.py`, once |
| `ModuleNotFoundError` | Activate the environment: `conda activate inplot` or `conda activate abnb` |

**Are the numbers the same as in the Airbnb project?** Make the same ones in both, and run `python scripts/compare_with_airbnb.py`. Two charts change on purpose: see `CHANGELOG.md`, 1.3.0.

## Privacy

`data/input/` has one row per listing. Each one has a code of this project in place of its Airbnb number. It is for your computer, not to publish, and `.gitignore` keeps it out of the repository. The titles of the listings are not exported, only which promises each one makes. The posters and their tables show neighborhoods and buildings, and not each listing. The charts by month show single prices only with `--private`: do not publish those. `poster_ratings.py` draws one dot for each apartment: that poster is not for publishing either.

**Before publishing**, run `python scripts/start_config.py --check`, which looks for your settings, and `python scripts/check_public.py`. The second one looks for listing numbers, tables of listings and folders of your computer in what would go to the repository.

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
