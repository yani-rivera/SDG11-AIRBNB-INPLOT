# Layers style

Maps of one place stacked as tilted planes, with threads joining the same landmark on every plane.

    python run_layers.py --config config/layers.yaml

**Environment:** Python 3.10+ with `numpy`, `matplotlib`, `pillow`, `pyyaml`, `opencv-python`
(`pip install -r requirements_layers.txt` inside your project environment).

**Inputs:** clone `SDG11-TGU-EVOLUTION`, `SDG9-HND-NETWORKS` and `SDG11-CITY-PLACES` next to this project,
or change the paths in the config. Every layer must say where its data came from (`source`).

**Output:** `output/layers_<area>_<time>/` with PNG, PDF and `provenance.json`.

**Change it:** order, colours, tilt and spacing are in `config/layers.yaml`; landmark names are in
`catalogs/landmarks_TGU.csv`.

**Limits**
- Rivers are traced from the colours of a rendered map, and short breaks are bridged with straight links.
  Use them for the poster, not for measuring.
- Landmark positions were read from the maps by eye.
- Place counts show what Overture lists, not every café or bakery in the city.
- No GeoPackage or companion graph yet.
