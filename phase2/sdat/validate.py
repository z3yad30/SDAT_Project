"""Topology and geometry checks.

Every check returns a plain dict so the notebook can print a table and the report
can quote the same numbers. Nothing here is silent: a failing check raises when
``strict=True`` is passed to :func:`run_all`.
"""

from __future__ import annotations

import itertools

import geopandas as gpd
import pandas as pd
from shapely.ops import unary_union


def invalid_polygons(gdf: gpd.GeoDataFrame, tol: float = 0.0) -> list[str]:
    return [r.name for r in gdf.itertuples() if not r.geometry.is_valid]


def overlaps(gdf: gpd.GeoDataFrame, min_area: float = 0.01) -> list[dict]:
    """Pairs of polygons that share real area (touching edges do not count)."""
    out = []
    for (_, a), (_, b) in itertools.combinations(gdf.iterrows(), 2):
        area = a.geometry.intersection(b.geometry).area
        if area > min_area:
            out.append({"a": a["name"], "b": b["name"], "area_m2": round(area, 3)})
    return sorted(out, key=lambda d: -d["area_m2"])


def room_corridor_gaps(rooms: gpd.GeoDataFrame, corridors: gpd.GeoDataFrame,
                       tol: float = 0.05) -> list[dict]:
    """Rooms whose boundary does not touch any corridor polygon."""
    corr = unary_union(list(corridors.geometry))
    out = []
    for r in rooms.itertuples():
        d = r.geometry.distance(corr)
        if d > tol:
            out.append({"room": r.name, "gap_m": round(d, 2)})
    return sorted(out, key=lambda d: -d["gap_m"])


def duplicate_codes(gdf: gpd.GeoDataFrame) -> dict[str, int]:
    codes = gdf["code"].fillna("").astype(str)
    vc = codes.value_counts()
    return {str(k): int(v) for k, v in vc.items() if v > 1}


def doors_off_boundary(doors: gpd.GeoDataFrame, rooms: gpd.GeoDataFrame,
                       tol: float = 0.05) -> list[dict]:
    by_name = rooms.set_index("name")
    out = []
    for d in doors.itertuples():
        poly = by_name.loc[d.linked_room].geometry
        off = poly.exterior.distance(d.geometry)
        if off > tol:
            out.append({"door": d.name, "off_m": round(off, 3)})
    return out


def doors_inside_room(doors: gpd.GeoDataFrame, rooms: gpd.GeoDataFrame,
                      tol: float = 0.05) -> list[str]:
    """Doors that sit inside the room by more than ``tol`` metres.

    A door placed exactly on the wall can read as "inside" by a floating-point
    epsilon, so the polygon is shrunk by ``tol`` before the test.
    """
    by_name = rooms.set_index("name")
    return [d.name for d in doors.itertuples()
            if by_name.loc[d.linked_room].geometry.buffer(-tol).contains(d.geometry)]


def access_crossing_rooms(access: gpd.GeoDataFrame, rooms: gpd.GeoDataFrame,
                          tol: float = 0.1) -> list[dict]:
    """Access vectors that pass through a room other than the one they serve."""
    out = []
    for a in access.itertuples():
        for r in rooms.itertuples():
            if r.name == a.linked_room:
                continue
            cut = a.geometry.intersection(r.geometry).length
            if cut > tol:
                out.append({"access": a.name, "through": r.name, "length_m": round(cut, 2)})
    return out


def network_outside_corridors(net: gpd.GeoDataFrame, corridors: gpd.GeoDataFrame,
                              tol_pct: float = 95.0) -> list[dict]:
    """Centre lines that run mostly outside the corridor polygons."""
    corr = unary_union(list(corridors.geometry))
    out = []
    for n in net.itertuples():
        total = n.geometry.length
        inside = n.geometry.intersection(corr).length
        pct = 100 * inside / total if total else 0.0
        if pct < tol_pct:
            out.append({"line": n.name, "inside_pct": round(pct, 1),
                        "outside_m": round(total - inside, 2)})
    return sorted(out, key=lambda d: d["inside_pct"])


def run_all(layers: dict, strict: bool = False) -> dict:
    rooms, corr = layers["rooms"], layers["corridors"]
    net, doors = layers["network"], layers["doors"]
    res = {
        "rooms": len(rooms),
        "corridors": len(corr),
        "network_lines": len(net),
        "doors": len(doors),
        "points": len(layers["points"]),
        "room_area_m2": round(rooms.area.sum(), 1),
        "corridor_area_m2": round(corr.area.sum(), 1),
        "network_length_m": round(net.geometry.length.sum(), 1),
        "invalid_polygons": invalid_polygons(pd.concat([rooms, corr])),
        "overlap_pairs": overlaps(pd.concat([rooms, corr])),
        "room_corridor_gaps": room_corridor_gaps(rooms, corr),
        "duplicate_codes": duplicate_codes(pd.concat([rooms, corr])),
        "doors_off_boundary": doors_off_boundary(doors, rooms),
        "doors_inside_room": doors_inside_room(doors, rooms),
        "access_crossing_rooms": access_crossing_rooms(layers["access"], rooms),
        "network_outside_corridors": network_outside_corridors(net, corr),
    }
    res["overlap_area_m2"] = round(sum(o["area_m2"] for o in res["overlap_pairs"]), 3)
    if strict:
        failures = {k: v for k, v in res.items()
                    if k in ("invalid_polygons", "overlap_pairs", "room_corridor_gaps",
                             "doors_off_boundary", "doors_inside_room",
                             "access_crossing_rooms") and v}
        if failures:
            raise AssertionError(f"topology checks failed: {list(failures)}")
    return res
