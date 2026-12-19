"""Georeferencing for the SDAT indoor map.

Two coordinate spaces
---------------------
pixel : the digitising space of the Phase 1 notebook (pixels of
        phase1/first_floorplan_l.png, y down, origin at the top left).
local : a building-local projected CRS in metres, x east, y north, anchored at
        the building's real position (ANCHOR_LAT, ANCHOR_LON).

pixel -> local is a similarity transform (uniform scale, rotation, translation).
It is defined once, as an ``affine.Affine``, and reused for the vector layers
and for the floor-plan raster, so the two always land on the same grid.

Calibration
-----------
Phase 1 assumed 0.10 m/px. Phase 2 replaces that with 0.12 m/px, fitted against
the OpenStreetMap footprint of the building (OSM way 118764092, "University
College", Western University, London, Ontario):

* the footprint's minimum rotated rectangle is 111.7 x 52.3 m;
* the digitised extent is 951.7 x 421.9 px;
* matching the long axes gives 111.7 / 951.7 = 0.1174 m/px, and a joint fit of
  scale, rotation and translation peaks at 0.120 m/px.

At 0.12 m/px the fitted transform puts 95.6 % of the digitised floor area inside
the OSM outline and covers 89.0 % of that outline (IoU 0.85). The Phase 1 value
is kept as PHASE1_SCALE_M so the difference stays measurable: it is 17 % short,
which is 31 % short in area.
"""

from __future__ import annotations

import math

from affine import Affine
from pyproj import CRS
from shapely.affinity import affine_transform
from shapely.geometry.base import BaseGeometry

# --- pixel space -----------------------------------------------------------
PX0 = 70.0   # pixel column that is local x = 0 before rotation
PY0 = 650.0  # pixel row that is local y = 0 before rotation

# --- scale ----------------------------------------------------------------
PHASE1_SCALE_M = 0.10      # the assumption used by phase1/indoor_map.ipynb
CALIBRATED_SCALE_M = 0.12  # fitted against the OSM footprint
PIXEL_SCALE_M = CALIBRATED_SCALE_M

# --- orientation and placement -------------------------------------------
ROTATION_DEG = 80.0                 # counter-clockwise in the y-up local frame
TRANSLATION = (11.821250, -56.556483)  # metres, applied after rotation

# --- CRS ------------------------------------------------------------------
ANCHOR_LAT = 43.0085963
ANCHOR_LON = -81.2732633
LOCAL_CRS = (
    f"+proj=tmerc +lat_0={ANCHOR_LAT} +lon_0={ANCHOR_LON} +k=1 "
    "+x_0=0 +y_0=0 +datum=WGS84 +units=m +no_defs"
)
WGS84 = "EPSG:4326"
UTM = "EPSG:32617"   # UTM zone 17N, London, Ontario

OSM_WAY = "118764092"


def pixel_affine(scale: float = PIXEL_SCALE_M,
                 rotation_deg: float = ROTATION_DEG,
                 translation: tuple[float, float] = TRANSLATION) -> Affine:
    """The pixel -> local affine used for vectors and rasters alike."""
    th = math.radians(rotation_deg)
    tx, ty = translation
    a = scale * math.cos(th)
    b = scale * math.sin(th)
    d = scale * math.sin(th)
    e = -scale * math.cos(th)
    c = tx - a * PX0 - b * PY0
    f = ty - d * PX0 - e * PY0
    return Affine(a, b, c, d, e, f)


def px_to_local(px: float, py: float) -> tuple[float, float]:
    """Convert one pixel coordinate to local metres."""
    x, y = pixel_affine() * (px, py)
    return float(x), float(y)


def geom_px_to_local(geom: BaseGeometry, **kw) -> BaseGeometry:
    """Apply the pixel -> local affine to a shapely geometry given in pixels."""
    aff = pixel_affine(**kw)
    return affine_transform(geom, [aff.a, aff.b, aff.d, aff.e, aff.c, aff.f])


def local_crs() -> CRS:
    return CRS.from_user_input(LOCAL_CRS)


def to_wgs84(gdf):
    """Reproject a GeoDataFrame from the local CRS to EPSG:4326."""
    return gdf.to_crs(WGS84)


def scale_report() -> dict:
    """The numbers behind the calibration, for the report and the notebook."""
    return {
        "phase1_scale_m_per_px": PHASE1_SCALE_M,
        "calibrated_scale_m_per_px": PIXEL_SCALE_M,
        "linear_change_pct": round(100 * (PIXEL_SCALE_M / PHASE1_SCALE_M - 1), 1),
        "area_change_pct": round(100 * ((PIXEL_SCALE_M / PHASE1_SCALE_M) ** 2 - 1), 1),
        "rotation_deg": ROTATION_DEG,
        "anchor_lat": ANCHOR_LAT,
        "anchor_lon": ANCHOR_LON,
        "osm_way": OSM_WAY,
    }
