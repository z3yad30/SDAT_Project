"""SDAT Phase 2: indoor GIS for University College, Level 1.

Modules
-------
georef    pixel -> building-local projected CRS (one affine, reused for vectors and rasters)
layers    build rooms, corridors, network, doors and points from data/*.csv
validate  topology and geometry checks that fail loudly
network   walkable graph, room reachability, distance to the nearest exit
"""

from . import georef, layers, network, validate  # noqa: F401

__all__ = ["georef", "layers", "validate", "network"]
