# The data: what each table is, and what we expect from it

The posters read nine files from `data/input/<city>/`. **Ours are not published,** because some have one row per listing, and a host could recognize their own. This page describes them, so that you can make yours.

In the original project they are written by `scripts/export_inplot.py`, of SDG11-TGU-AIRBNB. They are not edited by hand: correct them where they come from, and export again.

## What we expect from all of them

- **A code of your own for each listing,** in place of its number on the platform. The same listing has the same code in every table and every month.
- **No titles, links, addresses or hosts.** From a title, only which promises it makes.
- **Asking prices,** in US dollars for one night. If the page shows the price of a whole stay, divide it by its nights; a monthly price, by 30.
- **One row per listing and month.** A listing seen in several months has several rows. The posters take the median of its prices, so that it counts once.
- **Months** as `2026_05`.
- **An empty cell when something is not known.** Do not write 0, and do not guess.
- **CSV, in UTF-8 with BOM** (`utf-8-sig`). Names keep their accents and Ñ.

| File | One row per | It has listings |
|---|---|---|
| `prices.csv` | listing and month | **Yes: do not publish** |
| `buildings.csv` | listing and month | **Yes: do not publish** |
| `cards.csv` | listing and month | **Yes: do not publish** |
| `titles.csv` | listing and month | **Yes: do not publish** |
| `building_points.csv` | building | No |
| `building_names.csv` | way of writing a building | No |
| `neighborhoods.csv` | neighborhood | No |
| `promises.csv` | promise | No |
| `manifest.json` | the whole export | No |

## prices.csv

The main table. Without it there are no posters.

| Column | What it means |
|---|---|
| `listing` | Your code for the listing |
| `month` | The month in which it was seen |
| `type` | The kind of place: `Apartment`, `House`, `Room`, `Hotel`... |
| `price` | Asking price for one night, USD |
| `uid` | Its neighborhood, as in `SDG11UID` of `neighborhoods.csv`. `NO_UID` when it is not known |

**Check:** no price is zero or negative. Look at the highest and the lowest ones: a price ten times higher than the rest may have an extra zero.

## buildings.csv

| Column | What it means |
|---|---|
| `listing`, `month` | As in `prices.csv` |
| `building` | The building, as in `building_points.csv` |

**Check:** every building is in `building_points.csv`. Many listings will have no known building. That is normal, and the posters say how many.

## cards.csv

What the card of the listing shows.

| Column | What it means |
|---|---|
| `listing_id`, `month` | The same code and month as in `prices.csv`. Only the name of the column changes |
| `bedrooms` | Number of bedrooms |
| `studio` | Whether it is a studio |
| `rating` | The rating of the guests, out of 5. Empty when it has none |
| `reviews` | Number of reviews. With fewer than 3, the rating is not used (`min_reviews`) |

**Check:** ratings go from 1 to 5. A new listing has an empty rating, and not a 0.

## titles.csv

What each title promises, without the title.

| Column | What it means |
|---|---|
| `id`, `month` | The same code and month as in `prices.csv` |
| `has_title` | Whether the listing had a title |
| `US Embassy`, `View`, `Pool`, `Parking`... | One column for each promise of `promises.csv`: whether the title makes it |

The names of the places are those of Tegucigalpa. For your city, use yours, the same here and in `promises.csv`.

**Check:** a title can make several promises, or none. A promise is what the host writes, and not what the home has.

## promises.csv

| Column | What it means |
|---|---|
| `name` | The promise, exactly as its column in `titles.csv` |
| `kind` | `attractor` = a place nearby. `amenity` = something the home has. `wording` = a sweet word, such as "luxury" or "cozy" |

## building_points.csv

| Column | What it means |
|---|---|
| `building` | The name shown on the posters |
| `neighborhood`, `SDG11UID` | Its neighborhood, and the code of it |
| `n_listings` | How many listings were found in it |
| `lat`, `lon` | Position in decimal degrees (WGS 84) |
| `source` | Where the position comes from |
| `checked` | Whether a person has looked at the point on a map |
| `kind` | `complex` = a group of low buildings, and not a tower |

**Check:** each point is on its building, and not on the street or on the one next door. The distances of the posters depend on it.

## building_names.csv

A building is often written in several ways. This table brings them together.

| Column | What it means |
|---|---|
| `as_written` | The name as found |
| `building` | The one name used for it, as in `building_points.csv` |

**Check:** two buildings with similar names are not brought together by mistake. This takes someone who knows the city.

## neighborhoods.csv

| Column | What it means |
|---|---|
| `SDG11UID` | The code of the neighborhood. It is also in your map layer (`join_column` in `config/poster_map.json`) |
| `neighborhood` | Its name |

**Check:** every code is in the map layer. One that is not there is not drawn.

## manifest.json

Written by the export, never by hand: which tables there are, and a fingerprint (sha256) of each one. If a table changes after the export, the posters stop and say so.

## The places around: data/places/

Restaurants, shops and health care come from **Overture Maps**, through SDG11-HND-CITY-PLACES. They are public. Each poster names the release it used.

**What we expect:** they show businesses with a digital presence, and not every business. A neighborhood that looks empty may only be less visible.

## Before you publish

- Share totals and medians by building or neighborhood, never the four tables with listings.
- With fewer than 5 listings, give the number and not the price (`min_listings`).
- Run `python scripts/check_public.py`.
