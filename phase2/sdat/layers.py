"""Build the Phase 2 layers from the digitising tables in ``data/``.

Phase 1 kept the digitised geometry as Python literals inside the notebook.
Phase 2 keeps the same numbers as data (pixel coordinates, WKT), and this module
turns them into GeoDataFrames in the building-local CRS defined by
:mod:`sdat.georef`. The geometry is therefore identical to Phase 1 up to the
similarity transform, and the notebook no longer carries 400 lines of literals.
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely import wkt
from shapely.geometry import LineString, Point
from shapely.ops import nearest_points, unary_union

from . import georef

DATA = Path(__file__).resolve().parent.parent / "data"

ROOM_TABLE = "rooms.csv"
CORRIDOR_TABLE = "corridors.csv"
NETWORK_TABLE = "network.csv"
POINTS_TABLE = "entrances_junctions.csv"
OVERRIDE_TABLE = "door_overrides.csv"


def _read(name: str) -> pd.DataFrame:
    return pd.read_csv(DATA / name)


def polygons(table: str) -> gpd.GeoDataFrame:
    """Read a polygon table and return it in the local CRS."""
    df = _read(table)
    geom = [georef.geom_px_to_local(wkt.loads(g)) for g in df["geometry_px"]]
    gdf = gpd.GeoDataFrame(df.drop(columns=["geometry_px"]), geometry=geom,
                           crs=georef.LOCAL_CRS)
    gdf["area_m2"] = gdf.geometry.area.round(2)
    gdf["is_corridor"] = gdf["category"].eq("Circulation")
    return gdf


def rooms() -> gpd.GeoDataFrame:
    return polygons(ROOM_TABLE)


def corridors() -> gpd.GeoDataFrame:
    return polygons(CORRIDOR_TABLE)


def network() -> gpd.GeoDataFrame:
    """Corridor centre lines, in the local CRS, with length in metres."""
    df = _read(NETWORK_TABLE)
    geom = [georef.geom_px_to_local(wkt.loads(g)) for g in df["geometry_px"]]
    gdf = gpd.GeoDataFrame(df.drop(columns=["geometry_px"]), geometry=geom,
                           crs=georef.LOCAL_CRS)
    gdf["length_m"] = gdf.geometry.length.round(2)
    return gdf


def control_points() -> gpd.GeoDataFrame:
    """Entrances and corridor junctions, digitised directly in pixel space."""
    df = _read(POINTS_TABLE)
    geom = [Point(*georef.px_to_local(px, py)) for px, py in zip(df["px"], df["py"])]
    return gpd.GeoDataFrame(df.drop(columns=["px", "py"]), geometry=geom,
                            crs=georef.LOCAL_CRS)


def door_overrides() -> dict[str, Point]:
    df = _read(OVERRIDE_TABLE)
    return {r.room: Point(*georef.px_to_local(r.px, r.py)) for r in df.itertuples()}


def doors(room_gdf: gpd.GeoDataFrame, net: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """One door (or stair entry) per room, on the room boundary facing the network.

    Same rule as Phase 1: from the room centroid, find the nearest point on the
    corridor network, then project it onto the room's exterior. Two rooms get a
    hand-placed override from ``data/door_overrides.csv``.
    """
    net_union = unary_union(list(net.geometry))
    overrides = door_overrides()
    rows = []
    for r in room_gdf.itertuples():
        if r.name in overrides:
            door = overrides[r.name]
        else:
            target = nearest_points(r.geometry.centroid, net_union)[1]
            door = nearest_points(r.geometry.exterior, target)[0]
        is_stair = r.category == "Stair"
        rows.append({
            "name": f"{'Entry' if is_stair else 'Door'} - {r.name}",
            "type": "Stair Entry" if is_stair else "Door",
            "linked_room": r.name,
            "geometry": door,
        })
    gdf = gpd.GeoDataFrame(rows, geometry="geometry", crs=georef.LOCAL_CRS)
    gdf["distance_to_network_m"] = [
        round(g.distance(net_union), 3) for g in gdf.geometry
    ]
    return gdf


def access_lines(door_gdf: gpd.GeoDataFrame, net: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Door access vectors: the shortest line from each door to the network."""
    net_union = unary_union(list(net.geometry))
    rows = []
    for r in door_gdf.itertuples():
        target = nearest_points(r.geometry, net_union)[1]
        rows.append({
            "name": f"Access - {r.linked_room}",
            "type": "Door Access",
            "linked_room": r.linked_room,
            "geometry": LineString([r.geometry, target]),
        })
    gdf = gpd.GeoDataFrame(rows, geometry="geometry", crs=georef.LOCAL_CRS)
    gdf["length_m"] = gdf.geometry.length.round(2)
    return gdf


def all_points(door_gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Doors, stair entries, entrances and junctions in one point layer."""
    pts = control_points()
    pts = pts[["name", "type", "geometry"]].copy()
    pts["linked_room"] = ""
    d = door_gdf[["name", "type", "linked_room", "geometry"]].copy()
    out = gpd.GeoDataFrame(pd.concat([d, pts], ignore_index=True),
                           geometry="geometry", crs=georef.LOCAL_CRS)
    out["x_coord"] = out.geometry.x.round(3)
    out["y_coord"] = out.geometry.y.round(3)
    return out


def build_all() -> dict[str, gpd.GeoDataFrame]:
    """Every vector layer, in the order the notebook uses them."""
    room_gdf = rooms()
    corr_gdf = corridors()
    net = network()
    door_gdf = doors(room_gdf, net)
    acc = access_lines(door_gdf, net)
    pts = all_points(door_gdf)
    lines = gpd.GeoDataFrame(
        pd.concat([net, acc], ignore_index=True), geometry="geometry",
        crs=georef.LOCAL_CRS)
    return {
        "rooms": room_gdf,
        "corridors": corr_gdf,
        "network": net,
        "doors": door_gdf,
        "access": acc,
        "points": pts,
        "lines": lines,
    }
