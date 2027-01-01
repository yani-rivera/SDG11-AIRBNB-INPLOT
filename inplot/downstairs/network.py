"""Street network: distances along the streets, in both directions (as on foot)."""
import heapq
from collections import defaultdict

import geopandas as gpd
import pandas as pd
from shapely import STRtree

from .config import resolve


class Network:
    def __init__(self, cfg: dict):
        folder = resolve(cfg["inputs"]["network"]["path"])
        # overview.geojson has the main streets, chunks/ the rest. Without one of them the city breaks apart.
        files = [folder / "overview.geojson", *sorted((folder / "chunks").glob("*.geojson"))]
        if not files[0].exists() or len(files) == 1:
            raise SystemExit(f"{folder} needs both overview.geojson and chunks/*.geojson")
        g = pd.concat([gpd.read_file(f) for f in files]).drop_duplicates("id")
        self.streets = g.to_crs(cfg["area"]["metric_crs"]).reset_index(drop=True)
        self.files = files
        self.edges, self.near = [], defaultdict(list)
        for street_id, line in zip(self.streets.id, self.streets.geometry):
            a, b = street_id.split("_")[1:3]                  # way_nodeA_nodeB_key
            self.edges.append((a, b, line.length))
            self.near[a].append((b, line.length))
            self.near[b].append((a, line.length))
        self.tree = STRtree(self.streets.geometry.values)
        self.connected_share = self._largest_part() / len(self.near)
        if self.connected_share < 0.9:
            raise SystemExit(f"Only {self.connected_share:.0%} of the network is connected: streets are missing.")

    def _largest_part(self) -> int:
        seen, best = set(), 0
        for start in list(self.near):
            if start in seen:
                continue
            seen.add(start)
            stack, size = [start], 0
            while stack:
                size += 1
                for n, _ in self.near[stack.pop()]:
                    if n not in seen:
                        seen.add(n)
                        stack.append(n)
            best = max(best, size)
        return best

    def snap(self, point) -> tuple:
        """Nearest street: (street, metres along it, metres away from it)."""
        i = int(self.tree.nearest(point))
        line = self.streets.geometry.iloc[i]
        return i, line.project(point), line.distance(point)

    def reach(self, start: tuple, limit: float) -> dict:
        """Metres from the start to every corner within the limit."""
        i, along, _ = start
        a, b, length = self.edges[i]
        done, heap = {}, [(along, a), (length - along, b)]
        heapq.heapify(heap)
        while heap:
            d, node = heapq.heappop(heap)
            if node in done or d > limit:
                continue
            done[node] = d
            for other, step in self.near[node]:
                if other not in done:
                    heapq.heappush(heap, (d + step, other))
        return done

    def distance(self, done: dict, start: tuple, end: tuple) -> float:
        """Metres from the start to a snapped place, plus its distance from the street."""
        j, along, off = end
        a, b, length = self.edges[j]
        d = min(done.get(a, float("inf")) + along, done.get(b, float("inf")) + length - along)
        if j == start[0]:
            d = min(d, abs(along - start[1]))
        return d + off
