"""POIs and road-network distances from the Geofabrik Taiwan extract (OpenStreetMap).

POI tag -> category mapping (AST-GIN style, one dominant category per station):
  transportation : railway=station|halt|subway_entrance, public_transport=station,
                   amenity=bus_station|ferry_terminal|parking|fuel|taxi|car_rental,
                   aeroway=aerodrome|terminal, highway=services|rest_area
                   (highway=bus_stop excluded: ubiquitous, would swamp every station;
                    amenity=charging_station excluded: it is the target itself)
  catering       : amenity=restaurant|cafe|fast_food|food_court|bar|pub|ice_cream|biergarten
  shopping       : shop=* (except the life-service shops listed under living), amenity=marketplace
  education      : amenity=school|university|college|kindergarten|library|language_school|driving_school
  accommodation  : tourism=hotel|motel|hostel|guest_house|apartment|chalet|camp_site
  medical        : amenity=hospital|clinic|doctors|dentist|pharmacy, healthcare=*
  living         : amenity=bank|atm|post_office|townhall|police|fire_station|community_centre|
                   place_of_worship|social_facility|cinema|theatre|toilets,
                   leisure=park|sports_centre|fitness_centre|stadium|playground,
                   tourism=attraction|museum|zoo|theme_park,
                   shop=hairdresser|beauty|laundry|dry_cleaning|massage
  office (9th)   : office=*, building=office|commercial
  other          : station with no mapped POI inside the radius
In the 8-category variant office POIs are not counted; in the 9-category variant they are.
"""
from __future__ import annotations

import sys
from collections import Counter

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

from .config import data_dir, done, load_config, path
from .geo import haversine_matrix, to_xy_m

CATS8 = ["transportation", "catering", "shopping", "education", "accommodation", "medical", "living", "other"]
CATS9 = CATS8[:-1] + ["office", "other"]

_TRANS_RAIL = {"station", "halt", "subway_entrance"}
_TRANS_AMEN = {"bus_station", "ferry_terminal", "parking", "fuel", "taxi", "car_rental"}
_CATER = {"restaurant", "cafe", "fast_food", "food_court", "bar", "pub", "ice_cream", "biergarten"}
_EDU = {"school", "university", "college", "kindergarten", "library", "language_school", "driving_school"}
_ACCOM = {"hotel", "motel", "hostel", "guest_house", "apartment", "chalet", "camp_site"}
_MED = {"hospital", "clinic", "doctors", "dentist", "pharmacy"}
_LIV_AMEN = {"bank", "atm", "post_office", "townhall", "police", "fire_station", "community_centre",
             "place_of_worship", "social_facility", "cinema", "theatre", "toilets"}
_LIV_LEIS = {"park", "sports_centre", "fitness_centre", "stadium", "playground"}
_LIV_TOUR = {"attraction", "museum", "zoo", "theme_park"}
_LIV_SHOP = {"hairdresser", "beauty", "laundry", "dry_cleaning", "massage"}

DRIVABLE = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential",
            "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link",
            "living_street", "service", "road"}


def categorize(tags) -> str | None:
    g = tags.get
    a = g("amenity")
    if a == "charging_station":
        return None
    if g("railway") in _TRANS_RAIL or g("public_transport") == "station" or a in _TRANS_AMEN \
            or g("aeroway") in {"aerodrome", "terminal"} or g("highway") in {"services", "rest_area"}:
        return "transportation"
    if a in _CATER:
        return "catering"
    if a in _EDU:
        return "education"
    if g("tourism") in _ACCOM:
        return "accommodation"
    if a in _MED or g("healthcare"):
        return "medical"
    s = g("shop")
    if a in _LIV_AMEN or g("leisure") in _LIV_LEIS or g("tourism") in _LIV_TOUR or s in _LIV_SHOP:
        return "living"
    if s or a == "marketplace":
        return "shopping"
    if g("office") or g("building") in {"office", "commercial"}:
        return "office"
    return None


def extract_osm(cfg=None):
    """One pass over the pbf: POI points and drivable road segments."""
    import osmium

    cfg = cfg or load_config()
    pbf = str(path(cfg, "osm_pbf"))

    class H(osmium.SimpleHandler):
        def __init__(self):
            super().__init__()
            self.poi = []
            self.u, self.v, self.w = [], [], []
            self.node_ll = {}

        def node(self, n):
            if n.tags:
                c = categorize(n.tags)
                if c and n.location.valid():
                    self.poi.append((n.location.lat, n.location.lon, c))

        def way(self, w):
            tags = w.tags
            hw = tags.get("highway")
            if hw in DRIVABLE and tags.get("access") not in {"private", "no"} and tags.get("area") != "yes":
                prev = None
                for nd in w.nodes:
                    if not nd.location.valid():
                        prev = None
                        continue
                    ref = nd.ref
                    if ref not in self.node_ll:
                        self.node_ll[ref] = (nd.location.lat, nd.location.lon)
                    if prev is not None:
                        self.u.append(prev)
                        self.v.append(ref)
                    prev = ref
            c = categorize(tags)
            if c and len(w.nodes) > 0:
                lats = [nd.location.lat for nd in w.nodes if nd.location.valid()]
                lons = [nd.location.lon for nd in w.nodes if nd.location.valid()]
                if lats:
                    self.poi.append((float(np.mean(lats)), float(np.mean(lons)), c))

    h = H()
    h.apply_file(pbf, locations=True, idx="flex_mem")
    poi = pd.DataFrame(h.poi, columns=["lat", "lon", "category"])
    refs = np.fromiter(h.node_ll.keys(), dtype=np.int64)
    ll = np.array(list(h.node_ll.values()), dtype=np.float64)
    order = np.argsort(refs)
    refs, ll = refs[order], ll[order]
    u = np.searchsorted(refs, np.asarray(h.u, dtype=np.int64))
    v = np.searchsorted(refs, np.asarray(h.v, dtype=np.int64))
    d = data_dir(cfg) / "osm"
    poi.to_parquet(d / "poi_points.parquet", index=False)
    np.savez_compressed(d / "road_graph.npz", lat=ll[:, 0], lon=ll[:, 1], u=u, v=v)
    done(f"OSM extracted: {len(poi):,} POIs ({dict(Counter(poi.category))}), "
         f"{len(refs):,} road nodes, {len(u):,} road segments")
    return poi


def station_poi(cfg, stations: pd.DataFrame, radius_m: float) -> pd.DataFrame:
    poi = pd.read_parquet(data_dir(cfg) / "osm" / "poi_points.parquet")
    P = to_xy_m(poi.lat.values, poi.lon.values)
    S = to_xy_m(stations.lat.values, stations.lon.values)
    tree = cKDTree(P)
    hits = tree.query_ball_point(S, r=radius_m)
    cats = poi.category.values
    rows = []
    for sid, idx in zip(stations.StationID.values, hits):
        c = Counter(cats[idx])
        rec = {"StationID": sid}
        for k in CATS9[:-1]:
            rec[f"n_{k}"] = c.get(k, 0)
        c8 = {k: c.get(k, 0) for k in CATS8[:-1]}
        c9 = {k: c.get(k, 0) for k in CATS9[:-1]}
        rec["poi8"] = max(c8, key=c8.get) if sum(c8.values()) > 0 else "other"
        rec["poi9"] = max(c9, key=c9.get) if sum(c9.values()) > 0 else "other"
        rows.append(rec)
    return pd.DataFrame(rows)


def road_distances(cfg, stations: pd.DataFrame, max_m: float, batch: int = 64,
                   min_component: int = 1000):
    """Shortest road distance (m) between stations up to max_m. Undirected graph
    (oneway ignored -> symmetric kernel). Returns (dist [N,N] with inf beyond max_m,
    snap distance per station in m)."""
    g = np.load(data_dir(cfg) / "osm" / "road_graph.npz")
    lat, lon, u, v = g["lat"], g["lon"], g["u"], g["v"]
    XY = to_xy_m(lat, lon)
    w = np.linalg.norm(XY[u] - XY[v], axis=1)
    n = len(lat)
    keep = u != v
    A = sparse.coo_matrix((w[keep], (u[keep], v[keep])), shape=(n, n)).tocsr()
    A = A.maximum(A.T).tocsr()
    ncomp, lab = connected_components(A, directed=False)
    sizes = np.bincount(lab)
    ok_nodes = np.where(sizes[lab] >= min_component)[0]
    tree = cKDTree(XY[ok_nodes])
    S = to_xy_m(stations.lat.values, stations.lon.values)
    snap_d, snap_i = tree.query(S)
    src = ok_nodes[snap_i]
    N = len(stations)
    D = np.full((N, N), np.inf)
    uniq, inv = np.unique(src, return_inverse=True)
    for b in range(0, len(uniq), batch):
        idx = uniq[b:b + batch]
        dist = dijkstra(A, directed=False, indices=idx, limit=max_m)
        sub = dist[:, uniq]                       # [batch, n_uniq]
        D_uniq_rows = sub[:, inv]                 # [batch, N]
        for r, node in enumerate(idx):
            rows = np.where(src == node)[0]
            D[rows] = D_uniq_rows[r]
        if (b // batch) % 10 == 0:
            print(f"  dijkstra {min(b + batch, len(uniq))}/{len(uniq)}", flush=True)
    # stations snapped to the same node: use haversine between them
    H = haversine_matrix(stations.lat.values, stations.lon.values,
                         stations.lat.values, stations.lon.values) * 1000
    same = (src[:, None] == src[None, :])
    D[same] = H[same]
    D = np.minimum(D, D.T)
    np.fill_diagonal(D, 0.0)
    return D, snap_d


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    extract_osm()
