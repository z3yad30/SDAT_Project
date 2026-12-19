"""The walkable network as a graph.

Nodes are coordinates (rounded to the centimetre), edges are corridor segments
and door access vectors, weighted by length in metres. The graph is what turns
three drawings into a network: it answers "can you walk from this room to that
entrance, and how far is it".
"""

from __future__ import annotations

import math

import networkx as nx
from shapely.geometry import MultiPoint
from shapely.geometry import Point
from shapely.ops import substring

from . import layers as _layers


def _key(pt) -> tuple[float, float]:
    return (round(pt[0], 2), round(pt[1], 2))


def _dist(a, b) -> float:
    return math.dist(a, b)


def build(net, access) -> nx.Graph:
    """Graph of the corridor network, cut at every access vector endpoint.

    Each centre line is cut at the projected position of every access endpoint
    that lies on it, so a door can join the network at the exact point where its
    access vector meets the corridor, not only at a digitised vertex.
    """
    g = nx.Graph()
    # every point where a connection can happen: access ends, and the ends of
    # every centre line (branches were digitised as separate polylines)
    ends = [a.geometry.coords[-1] for a in access.itertuples()]
    for ln in net.geometry:
        coords = list(ln.coords)
        ends.extend([coords[0], coords[-1]])
    for line in net.geometry:
        length = line.length
        dists = set()
        for e in ends:
            if line.distance(Point(e[0], e[1])) < 0.05:
                d = line.project(Point(e[0], e[1]))
                if 1e-6 < d < length - 1e-6:
                    dists.add(round(d, 6))
        cuts = [0.0] + sorted(dists) + [length]
        for a, b in zip(cuts, cuts[1:]):
            if b - a < 1e-9:
                continue
            piece = substring(line, a, b)
            p0, p1 = piece.coords[0], piece.coords[-1]
            g.add_edge(_key(p0), _key(p1), length=piece.length, kind="corridor")
    corridor_nodes = {n for n, d in g.degree()}
    for a in access.itertuples():
        start, end = a.geometry.coords[0], a.geometry.coords[-1]
        k0, k1 = _key(start), _key(end)
        if k1 not in corridor_nodes:
            near = [n for n in corridor_nodes
                    if abs(n[0] - k1[0]) < 0.25 and abs(n[1] - k1[1]) < 0.25]
            if near:
                k1 = min(near, key=lambda n: _dist(n, k1))
        g.add_edge(k0, k1, length=_dist(start, end), kind="access")
    return g


def entrance_nodes(points) -> list[tuple[float, float]]:
    return [_key((p.geometry.x, p.geometry.y))
            for p in points.itertuples() if p.type == "Entrance"]


def reachable(g: nx.Graph, points, doors) -> tuple[set, list]:
    """Rooms whose door is in the same component as at least one entrance."""
    sources = entrance_nodes(points)
    seen = set()
    for s in sources:
        if s in g:
            seen |= nx.node_connected_component(g, s)
    ok, bad = set(), []
    for d in doors.itertuples():
        node = _key((d.geometry.x, d.geometry.y))
        (ok.add(d.linked_room) if node in seen else bad.append(d.linked_room))
    return ok, bad


def distances_to_exits(g: nx.Graph, points, doors) -> dict[str, float]:
    """Shortest walking distance from each room's door to the nearest entrance."""
    sources = [s for s in entrance_nodes(points) if s in g]
    if not sources:
        return {}
    lengths = nx.multi_source_dijkstra_path_length(g, sources, weight="length")
    out = {}
    for d in doors.itertuples():
        node = _key((d.geometry.x, d.geometry.y))
        if node in lengths:
            out[d.linked_room] = round(float(lengths[node]), 1)
    return out


def summary(g: nx.Graph) -> dict:
    return {
        "nodes": g.number_of_nodes(),
        "edges": g.number_of_edges(),
        "components": nx.number_connected_components(g),
        "total_length_m": round(sum(d["length"] for *_, d in g.edges(data=True)), 1),
    }
