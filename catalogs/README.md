# Catalogs

Small tables and drawings that a **person** makes or checks. The code proposes; someone who knows the city decides. What is written here comes before what the code finds by itself.

**What we expect from all of them**

- Every line says where it comes from (`source`).
- An empty cell means "nobody knows yet". It never means "no".
- Names are written exactly as in the exported tables, with accents and Ñ. "Torre Ô" and "Torre O" are two different names.
- Tables are CSV, in UTF-8 with BOM (`utf-8-sig`), so that Excel opens them well.

| File | What it is | Who fills it in | In the repository |
|---|---|---|---|
| `focus_points.csv` | Landmarks and their positions | `find_attractors.py` proposes, a person checks | Yes |
| `palettes_custom.yaml` | The colour palettes | The author | Yes |
| `on_foot_check_<city>.csv` | What the map did not find near each building | Someone who knows the place | No. `poster_on_foot.py` makes it |
| `building_outlines_<city>.gpkg` | Outlines of buildings, drawn by hand | The author, in QGIS | No. `building_outlines.py` makes it |

## focus_points.csv

Places that can be the centre of a rose (`poster_petals.py`) or a landmark on a map.

| Column | What it means |
|---|---|
| `name` | The name of the place, the same as in `places` of `config/poster_petals.json` |
| `query` | What to look for in OpenStreetMap |
| `lat`, `lon` | Position in decimal degrees (WGS 84). In Honduras, `lon` is negative |
| `source` | Where the position comes from: data set, release and identifier |
| `checked` | `yes` when a person has looked at the point on a map. Otherwise empty |

Example:

```
name,query,lat,lon,source,checked
Main square,"Main square, Your City",14.1000,-87.2000,"Overture Maps 2026-12-16.0, Main Square, <id>",yes
```

**It is ready when** every place that you use has a position, a source and `yes`. What's Downstairs uses only points with `yes`. A place without a position can stay in the list: it is waiting.

To propose positions: `python scripts/find_attractors.py`, or `python scripts/poster_petals.py --find`. Then look at each one: a mall can have its pin at the entrance of the car park.

## on_foot_check_\<city\>.csv

One line for each question that the map could not answer: is there at least one place of this kind near this building? Used by "Everything You Need, on Foot".

| Column | What it means |
|---|---|
| `building` | The building, as in `building_points.csv` |
| `kind` | The kind of place, as in the columns of `config/downstairs.yaml` |
| `answer` | `yes` = there is at least one. `no` = someone went to check and there is none. Empty = nobody knows yet |
| `place` | The name of the place found, when the answer is yes |
| `checked_on` | The date of the check, YYYY-MM-DD |
| `source` | How it is known: a visit, a call, the directory of a mall |
| `hints` | Written by the script: places that may be the answer, with the confidence of Overture (0 to 1) and the distance |

Example:

```
building,kind,answer,place,checked_on,source,hints
Example Tower,Laundry,yes,Example Laundry,2027-01-15,visit,"Example Laundry (0.28, 167 m)"
Example Tower,Gyms,no,,2027-01-15,visit,
```

**It is ready when** every line has an answer, a date and a source. A hint is not an answer: a low confidence can be a business that closed. Until then the poster shows "Not found yet, to be checked", and that is correct.

## building_outlines_\<city\>.gpkg

The outline of each building, when Overture does not have it or has it wrong. Used by the roses, to know which places are inside. These come before those of Overture.

| | |
|---|---|
| Layer | `outlines`, polygons |
| Coordinates | UTM 16N, in metres (EPSG:32616) for Honduras |
| `building` | The building, exactly as in `building_points.csv` |
| `Name` | Free text, for the person who draws |

**What we expect from an outline**

- It follows the walls of the building, and not the whole property.
- The position of the building is inside it, or 3 m away at most (`find_m`).
- It has 150 m² or more (`min_outline_m2`). A smaller one is a guard house or a roof.
- Its line does not cross itself. In QGIS: *Vector > Geometry Tools > Check Validity*.
- You know which image it was drawn over, and its license allows it.

**It is ready when** `python scripts/building_outlines.py` says that every building has a good outline.

## palettes_custom.yaml

Each palette has a name and these fields. Change it by hand or with `scripts/palettes_cli.py`, if you have it.

| Field | What it means |
|---|---|
| `colors` | The colours in order, `#rrggbb` |
| `light`, `shadow` | Colours of the lit and shaded lines, for relief maps |
| `kind` | The use it was made for |
| `description` | In a few words, what it looks like |
| `derived_from` | The palette it comes from, if any |
| `check` | What the checker said: `passed` and its `warnings` |
| `author`, `created` | Who made it, and when |

To use one in the posters: `"spec": "custom:morado_crema"`, in `palette` of `config/poster_map.json`.

**It is ready when** the colours go from dark to light, or the other way, without going back. With a warning it can still be used: read the warning first. If a palette comes from another library, keep its name in `derived_from` or `description`, to give credit.
