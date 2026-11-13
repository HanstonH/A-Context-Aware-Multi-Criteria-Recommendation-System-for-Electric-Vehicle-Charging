"""Geodesic helpers."""
from __future__ import annotations

import numpy as np

R_EARTH_KM = 6371.0088


def haversine_matrix(lat1, lon1, lat2, lon2) -> np.ndarray:
    """Pairwise great-circle distances in km, shape [len(lat1), len(lat2)]."""
    la1, lo1 = np.radians(np.asarray(lat1))[:, None], np.radians(np.asarray(lon1))[:, None]
    la2, lo2 = np.radians(np.asarray(lat2))[None, :], np.radians(np.asarray(lon2))[None, :]
    a = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
    return 2 * R_EARTH_KM * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def to_xy_m(lat, lon, lat0: float = 23.7) -> np.ndarray:
    """Local equirectangular projection (meters); adequate for nearest-node snapping in Taiwan."""
    lat = np.asarray(lat, dtype=float)
    lon = np.asarray(lon, dtype=float)
    x = np.radians(lon) * R_EARTH_KM * 1000 * np.cos(np.radians(lat0))
    y = np.radians(lat) * R_EARTH_KM * 1000
    return np.column_stack([x, y])
