"""Building x bedrooms grid: one row per building, one column per size, with
all known buildings in the first row as the reference."""

import pandas as pd

from inplot.charts.sizes import size_order

SEP = " | "


def to_grid_rows(rows: pd.DataFrame, all_label: str) -> pd.DataFrame:
    """`uid` becomes 'building | size'; every row is repeated for the reference."""
    rows = rows.assign(building=rows["uid"])
    both = pd.concat([rows.assign(building=all_label), rows], ignore_index=True)
    return both.assign(uid=both["building"] + SEP + both["size"])


def grid_panels(grid: pd.DataFrame, cfg: dict, all_label: str) -> tuple[list[str], int, int]:
    """Panels row by row, number of columns, and buildings with too few listings.
    A building gets a row if at least one of its sizes has enough listings."""
    sel = cfg["selection"]
    n = grid.groupby(["building", "size", "month"]).size()
    boxes = (n >= cfg["min_n_for_box"]).groupby(["building", "size"]).sum()
    ok = boxes[boxes >= sel["min_box_months"]].reset_index()
    sizes = sorted(ok.loc[ok["building"] == all_label, "size"].unique(), key=size_order)
    count = grid[grid["building"] != all_label]["building"].value_counts()
    if sel.get("uids"):
        missing = [b for b in sel["uids"] if b not in count.index]
        if missing:
            print(f"WARNING: buildings with no data: {missing}")
        chosen, few = [b for b in sel["uids"] if b in count.index], 0
        sizes = sizes or sorted(grid["size"].unique(), key=size_order)
    else:
        good = set(ok["building"]) - {all_label}
        chosen = [b for b in count.index if b in good][:cfg["max_buildings_in_grid"]]
        few = len(count) - len(good)
    return [b + SEP + s for b in [all_label] + chosen for s in sizes], len(sizes), few
