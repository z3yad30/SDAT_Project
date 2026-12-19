# SDAT Project — indoor vector map of University College, Level 1

Course project for **Spatial Data Acquisition Techniques (SDAT)**.
The building is University College, Western University (London, Ontario), Level 1,
from the *University College Modernization Project* drawing set
(architects Tillmann Ruth Robinson, sheet dated 2016-04-18, drawing scale 1" = 30'-0").

The repository has two stages. **Phase 1 is the submitted Assignment 1** and is kept
exactly as it was handed in. **Phase 2 is the current work**: it turns the same
digitising into a georeferenced, checked, exportable indoor GIS, following chapters
1 to 5 of [PyGIS](https://pygis.io/docs/).

```
.
├── phase1/     Assignment 1, unchanged
├── phase2/     Phase 2: notebook, package, data, maps
└── README.md
```

## Install dependencies

Python 3.10 or newer. All commands are `cmd`, run from the repository root:

```bat
py -3 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

`requirements.txt` pins every library that Phase 1 and Phase 2 import, at the
versions the notebooks were last run with (the first cell of
`phase2/indoor_gis.ipynb` prints the three that matter most: geopandas 1.1.4,
rasterio 1.4.4, numpy 2.2.6).

**System-level packages.** `geopandas`, `rasterio` and `pyproj` install as wheels
that already contain GDAL, PROJ and GEOS, so a normal `pip install` on Windows needs
no separate GDAL install, no `PATH` edit and no OSGeo4W. A system GDAL is only needed
when you build those packages from source, or when you would rather use conda:

```bat
conda install -c conda-forge geopandas rasterio pyproj
```

On Linux, where wheels are not always published, install the system libraries first:

```bash
sudo apt-get install gdal-bin libgdal-dev libproj-dev libgeos-dev
```

**Then run the notebooks** - see "How to run" under Phase 2 below.

## Phase 1 — the assignment (unchanged)

| File | What it is |
|---|---|
| `indoor_map.ipynb` | the whole assignment: digitising, three layers, CSV export, plot |
| `indoor_map.png` | the cartographic output (300 dpi) |
| `indoor_points.csv` | the point layer, 76 rows |
| `first_floorplan_l.png` | the source floor plan |
| `floorplan_grid.png` | the plan with a metre grid, used to check the calibration |
| `Assignment#1_SpatialData.pdf` | the brief |
| `Assignment_1_692300066.zip` | the submission archive (empty in this repo) |

Phase 1 digitises every space in image pixels and converts to metres with a single
assumed factor, `0.10 m/px`. It produces three layers and a plot, but no coordinate
reference system, no spatial file format and no raster data. That is where Phase 2
starts.

## Phase 2 — the indoor GIS

`phase2/indoor_gis.ipynb` is the deliverable, one section per course chapter:

| Section | Chapter | What it adds |
|---|---|---|
| 1 | Spatial data types | the three layers rebuilt from CSV tables, attributes (department, area), a GeoPackage, the floor plan as a georeferenced GeoTIFF |
| 2 | Coordinate systems | one building-local projected CRS for everything, one affine for vectors and raster, the scale calibrated against OpenStreetMap |
| 3 | Vector operations | topology checks, buffers, nearest neighbour, selection, dissolve, spatial joins, door density, nearest-exit Thiessen zones |
| 4 | Raster operations | rasterised rooms and walkable mask, resampling to a north-up grid, masking, a sliding-window wall-density surface |
| 5 | OSM | the real building footprint, the clipping boundary, and the completeness figure |
| 6 | — | validation summary, walkable graph, room inventory, interactive map |

### Layout

```
phase2/
├── indoor_gis.ipynb      the notebook (runs top to bottom)
├── sdat/                 reusable code
│   ├── georef.py         pixel -> local CRS: the one affine, the calibration
│   ├── layers.py         build rooms, corridors, network, doors from data/*.csv
│   ├── validate.py       topology and geometry checks
│   └── network.py        walkable graph, reachability, distance to the nearest exit
├── data/                 inputs (digitising tables) and outputs (GeoPackage, rasters, CSV)
├── maps/                 figures and the interactive map
└── report/               the written report (kept out of git)
```

The digitising tables are data, not code: `rooms.csv`, `corridors.csv`,
`network.csv`, `entrances_junctions.csv`, `door_overrides.csv`, all in pixel
coordinates as WKT, plus `department_legend.csv` for the department names.

### How to run

With the environment from "Install dependencies" active:

```bat
cd phase2
jupyter nbconvert --to notebook --execute --inplace indoor_gis.ipynb
```

or open `indoor_gis.ipynb` and use Kernel → Restart & Run All. It reads only
`data/*.csv` and `../phase1/first_floorplan_l.png`, and writes `data/` and `maps/`.
It needs no network: the OSM extract is cached in `data/osm_buildings.geojson`
(set `LIVE_OSM = True` in section 5 to refetch with OSMnx).

### What it produces

| Path | What |
|---|---|
| `data/indoor.gpkg` | 6 layers, one CRS: `rooms`, `corridors`, `network`, `doors`, `points`, `building_footprint` |
| `data/indoor_points.geojson` | the point layer for use outside Python |
| `data/floorplan_level1.tif` | the floor plan as a north-up georeferenced raster |
| `data/rooms_raster.tif`, `data/walkable_mask.tif` | rasterised rooms and circulation |
| `data/wall_density.tif` | sliding-window surface from the plan |
| `data/room_inventory.csv` | one row per space: area, doors, nearest exit, walking distance |
| `maps/*.png` | alignment, departments, door density (counts and KDE), nearest-exit zones, wall density, OSM overlay |
| `maps/interactive_map.html` | the same layers in a browser |

### The calibration result

Phase 1 assumed `0.10 m/px`. The OpenStreetMap footprint of the same building has a
minimum rotated rectangle of 111.7 x 52.3 m, while the digitised extent is 951.7 px
wide, so the real factor is about `0.1174 m/px`; a joint fit of scale, rotation and
translation peaks at `0.120 m/px`. Phase 2 uses 0.12, which is **20 % larger
linearly and 44 % larger in area** than Phase 1 reported. At that value 95.6 % of the
digitised floor area falls inside the OSM outline and 89.0 % of the outline is
covered (IoU 0.85).

### Validation (as run)

| Check | Result |
|---|---|
| layers exported | 6, all with a CRS |
| rooms / corridors | 60 / 9 |
| floor area | 2,245.4 m² rooms + 575.8 m² circulation |
| network length | 240.6 m |
| rooms reachable from an entrance | 60 of 60 (graph, 1 component) |
| walking distance to the nearest entrance | median 18.6 m, max 45.3 m |
| doors off their own boundary | 0 |
| access lines crossing another room | 0 |
| raster vs vector room area | 2,237.1 vs 2,245.4 m² (0.4 %) |
| overlapping polygon pairs | **23 open**, 49.7 m² in total |
| rooms not touching a corridor polygon | **13 open** (0.1 to 2.8 m) |
| centre lines partly outside corridor polygons | **5 open** |

The last three are inherited from Phase 1's hand digitising and are reported, not
hidden; the fix is to redigitise against the OSM footprint, which section 5 now
provides at the right scale.

## Attribution

The floor plan is a published drawing by architects Tillmann Ruth Robinson for
Western University (2016). It is used here for coursework only. The OSM footprint is
© OpenStreetMap contributors, ODbL.
