"""Road distances on the OSM drivable graph built by flip/src/osm.py (undirected, no speeds)."""
from __future__ import annotations

import numpy as np
from scipy import sparse
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

from .config import path

R_EARTH_M = 6_371_008.8


def to_xy_m(lat, lon, lat0: float = 23.7) -> np.ndarray:
    lat, lon = np.asarray(lat, float), np.asarray(lon, float)
    return np.column_stack([np.radians(lon) * R_EARTH_M * np.cos(np.radians(lat0)),
                            np.radians(lat) * R_EARTH_M])


class RoadGraph:
    def __init__(self, cfg, min_component: int = 1000):
        g = np.load(path(cfg, "flip_data") / "osm" / "road_graph.npz")
        self.lat, self.lon = g["lat"], g["lon"]
        u, v = g["u"], g["v"]
        self.xy = to_xy_m(self.lat, self.lon)
        keep = u != v
        u, v = u[keep], v[keep]
        w = np.linalg.norm(self.xy[u] - self.xy[v], axis=1)
        n = len(self.lat)
        A = sparse.coo_matrix((w, (u, v)), shape=(n, n)).tocsr()
        self.A = A.maximum(A.T).tocsr()
        _, lab = connected_components(self.A, directed=False)
        sizes = np.bincount(lab)
        self.ok_nodes = np.where(sizes[lab] >= min_component)[0]
        self.tree = cKDTree(self.xy[self.ok_nodes])

    def snap(self, lat, lon) -> tuple[np.ndarray, np.ndarray]:
        """Nearest node in a large component; returns (node ids, snap distance m)."""
        d, i = self.tree.query(to_xy_m(lat, lon))
        return self.ok_nodes[i], d

    def distances(self, src_nodes, dst_nodes, limit_m: float, batch: int = 8) -> np.ndarray:
        """Road distance (m) [len(src), len(dst)], inf beyond limit_m."""
        src_nodes = np.asarray(src_nodes)
        out = np.full((len(src_nodes), len(dst_nodes)), np.inf)
        for b in range(0, len(src_nodes), batch):
            d = dijkstra(self.A, directed=False, indices=src_nodes[b:b + batch], limit=limit_m)
            out[b:b + batch] = d[:, dst_nodes]
        return out
