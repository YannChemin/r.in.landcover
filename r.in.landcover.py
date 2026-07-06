#!/usr/bin/env python3
# %Module
# % description: Downloads and imports land cover / land use rasters from Microsoft Planetary Computer or Google Earth Engine using the cubo library.
# % keyword: Import
# % keyword: imagery
# % keyword: land cover
# % keyword: land use
# % keyword: LULC
# % keyword: STAC
# % keyword: Planetary Computer
# % keyword: ESA WorldCover
# % keyword: temporal
# % keyword: metadata
# %end

# %option
# % key: collection
# % type: string
# % required: yes
# % multiple: no
# % options: esa-worldcover,io-lulc-annual-v02,io-lulc-9-class,io-lulc,nrcan-landcover,drcog-lulc,cop-lc,modis-mcd12q1-061,dynamicworld
# % answer: esa-worldcover
# % descriptions: esa-worldcover;ESA WorldCover 10 m (2020-2021);io-lulc-annual-v02;Esri 10 m Annual LULC 9-class V2 (2017-2023);io-lulc-9-class;Esri 10 m Annual LULC 9-class V1 (2017-2022);io-lulc;Esri 10 m Land Cover 10-class (2017-2021);nrcan-landcover;Land Cover of Canada 30 m (2015-2020);drcog-lulc;Denver Regional LULC 1 m (2018-2020);cop-lc;Copernicus Global Land Cover 100 m (2015-2019);modis-mcd12q1-061;MODIS MCD12Q1 Land Cover Type 500 m (2001-present);dynamicworld;Google Dynamic World 10 m near-real-time (2015-present, GEE only)
# % description: Land cover collection to download
# % guisection: Input
# %end

# %option
# % key: start
# % type: string
# % required: yes
# % multiple: no
# % description: Start of requested period (YYYY or YYYY-MM-DD)
# % guisection: Filter
# %end

# %option
# % key: end
# % type: string
# % required: yes
# % multiple: no
# % description: End of requested period (YYYY or YYYY-MM-DD)
# % guisection: Filter
# %end

# %option
# % key: bands
# % type: string
# % required: no
# % multiple: yes
# % description: Asset/band names to download (default: auto-detected per collection)
# % guisection: Input
# %end

# %option
# % key: resolution
# % type: integer
# % required: no
# % multiple: no
# % answer: 0
# % description: Spatial resolution in metres (0 = use collection default)
# % guisection: Input
# %end

# %option
# % key: output
# % type: string
# % required: no
# % multiple: no
# % answer: landcover
# % description: Prefix for output raster map names
# % guisection: Output
# %end

# %option
# % key: stac
# % type: string
# % required: no
# % multiple: no
# % answer: https://planetarycomputer.microsoft.com/api/stac/v1
# % description: STAC endpoint URL
# % guisection: Input
# %end

# %option
# % key: strds
# % type: string
# % required: no
# % multiple: no
# % description: Name of the Space-Time Raster Dataset to create/extend (one STRDS per band)
# % guisection: Output
# %end

# %option
# % key: metadata
# % type: string
# % required: no
# % multiple: no
# % description: Directory for per-map metadata JSON files (alternative to -j)
# % guisection: Output
# %end

# %flag
# % key: g
# % description: Use Google Earth Engine instead of Planetary Computer
# %end

# %flag
# % key: c
# % description: Apply collection-specific color table and category labels after import
# %end

# %flag
# % key: j
# % description: Write per-map metadata JSON to $MAPSET/cell_misc/<map>/description.json
# %end

# %flag
# % key: l
# % description: List available years/dates and exit without downloading
# %end

# %flag
# % key: p
# % description: Print region info and exit
# %end

# %rules
# % exclusive: -g, stac
# % exclusive: -j, metadata
# %end

import json
import math
import os
import sys

import grass.script as gs

# ---------------------------------------------------------------------------
# Per-collection defaults
# ---------------------------------------------------------------------------

COLLECTION_DEFAULTS = {
    "esa-worldcover": {
        "bands": ["map"],
        "resolution": 10,
        "semantic_label": "LC_ESA_WC",
    },
    "io-lulc-annual-v02": {
        "bands": ["data"],
        "resolution": 10,
        "semantic_label": "LC_ESRI_LULC",
    },
    "io-lulc-9-class": {
        "bands": ["data"],
        "resolution": 10,
        "semantic_label": "LC_ESRI_9CL",
    },
    "io-lulc": {
        "bands": ["data"],
        "resolution": 10,
        "semantic_label": "LC_ESRI_10CL",
    },
    "nrcan-landcover": {
        "bands": ["landcover"],
        "resolution": 30,
        "semantic_label": "LC_NRCAN",
    },
    "drcog-lulc": {
        "bands": ["data"],
        "resolution": 1,
        "semantic_label": "LC_DRCOG",
    },
    "cop-lc": {
        "bands": ["discrete_classification"],
        "resolution": 100,
        "semantic_label": "LC_COP",
    },
    "modis-mcd12q1-061": {
        "bands": ["LC_Type1"],
        "resolution": 500,
        "semantic_label": "LC_MODIS",
    },
    "dynamicworld": {
        "cubo_collection": "GOOGLE/DYNAMICWORLD/V1",
        "gee_required": True,
        "bands": ["label"],
        "resolution": 10,
        "semantic_label": "LC_DW",
    },
}

# ---------------------------------------------------------------------------
# Color table rules per collection
# ---------------------------------------------------------------------------

COLOR_RULES = {
    "esa-worldcover": """\
10 0:100:0
20 255:187:34
30 255:255:76
40 240:150:255
50 250:0:0
60 180:180:180
70 240:240:240
80 0:100:200
90 0:150:160
95 0:207:117
100 250:230:160
nv 0:0:0
""",
    "io-lulc-annual-v02": """\
1 26:91:171
2 53:130:33
4 135:209:158
5 255:219:92
7 237:2:42
8 237:233:228
9 242:250:255
10 200:200:200
11 198:173:141
nv 0:0:0
""",
    "io-lulc-9-class": """\
1 26:91:171
2 53:130:33
4 135:209:158
5 255:219:92
7 237:2:42
8 237:233:228
9 242:250:255
10 200:200:200
11 198:173:141
nv 0:0:0
""",
    "io-lulc": """\
1 26:91:171
2 53:130:33
3 135:209:158
4 255:219:92
5 237:2:42
6 237:233:228
7 242:250:255
8 200:200:200
9 198:173:141
10 255:255:255
nv 0:0:0
""",
    "nrcan-landcover": """\
1 0:80:0
2 25:100:25
3 0:160:0
4 90:140:90
5 160:200:160
6 225:200:130
7 200:175:100
8 240:230:140
9 250:230:40
10 155:120:80
11 100:100:100
12 220:220:220
13 255:255:255
14 0:80:160
15 0:160:230
16 255:160:0
17 200:120:80
18 120:80:50
19 80:50:30
nv 0:0:0
""",
    "drcog-lulc": """\
1 26:91:171
2 53:130:33
3 255:219:92
4 237:2:42
5 200:200:200
6 237:233:228
7 135:209:158
8 198:173:141
9 0:150:160
10 255:255:255
nv 0:0:0
""",
    "cop-lc": """\
0 0:0:0
20 255:187:34
30 255:255:76
40 240:150:255
50 250:0:0
60 180:180:180
70 240:240:240
80 0:100:200
90 0:150:160
100 250:230:160
111 0:100:0
112 0:160:0
113 0:80:0
114 25:100:25
115 70:130:70
116 90:140:90
121 144:178:101
122 100:180:80
123 80:120:80
124 100:150:60
125 130:180:100
126 160:200:130
200 0:80:200
nv 0:0:0
""",
    "modis-mcd12q1-061": """\
1 0:80:0
2 0:160:0
3 0:100:40
4 25:130:40
5 60:150:60
6 200:130:40
7 220:180:60
8 130:100:40
9 220:180:100
10 220:220:100
11 0:160:160
12 240:200:100
13 200:50:40
14 200:180:100
15 240:240:240
16 180:180:140
17 0:80:200
255 0:0:0
nv 0:0:0
""",
    "dynamicworld": """\
0 26:91:171
1 53:130:33
2 180:210:100
3 135:209:158
4 255:219:92
5 188:142:66
6 237:2:42
7 180:160:130
8 242:250:255
nv 0:0:0
""",
}

# ---------------------------------------------------------------------------
# Category (class label) strings per collection
# ---------------------------------------------------------------------------

CATEGORY_RULES = {
    "esa-worldcover": """\
10|Tree cover
20|Shrubland
30|Grassland
40|Cropland
50|Built-up
60|Bare / sparse vegetation
70|Snow and ice
80|Permanent water bodies
90|Herbaceous wetland
95|Mangroves
100|Moss and lichen
""",
    "io-lulc-annual-v02": """\
1|Water
2|Trees
4|Flooded vegetation
5|Crops
7|Built area
8|Bare ground
9|Snow / ice
10|Clouds
11|Rangeland
""",
    "io-lulc-9-class": """\
1|Water
2|Trees
4|Flooded vegetation
5|Crops
7|Built area
8|Bare ground
9|Snow / ice
10|Clouds
11|Rangeland
""",
    "io-lulc": """\
1|Water
2|Trees
3|Flooded vegetation
4|Crops
5|Built area
6|Bare ground
7|Snow / ice
8|Clouds
9|Rangeland
10|Scrub / shrub
""",
    "nrcan-landcover": """\
1|Temperate or sub-polar needleleaf forest
2|Sub-polar taiga needleleaf forest
3|Tropical or sub-tropical broadleaf evergreen forest
4|Tropical or sub-tropical broadleaf deciduous forest
5|Temperate or sub-polar broadleaf deciduous forest
6|Mixed forest
7|Tropical or sub-tropical shrubland
8|Temperate or sub-polar shrubland
9|Tropical or sub-tropical grassland
10|Temperate or sub-polar grassland
11|Sub-polar or polar shrubland-lichen-moss
12|Sub-polar or polar grassland-lichen-moss
13|Sub-polar or polar barren-lichen-moss
14|Wetland
15|Cropland
16|Barren land
17|Urban and built-up
18|Water
19|Snow and ice
""",
    "drcog-lulc": """\
1|Water
2|Vegetation
3|Cropland
4|Built area
5|Impervious surface
6|Bare soil
7|Wetlands
8|Desert scrub
9|Riparian
10|Snow / ice
""",
    "cop-lc": """\
0|Unknown
20|Shrubs
30|Herbaceous vegetation
40|Cultivated / agriculture
50|Urban / built up
60|Bare / sparse vegetation
70|Snow and ice
80|Permanent water bodies
90|Herbaceous wetland
100|Moss and lichen
111|Closed forest - evergreen needleleaf
112|Closed forest - evergreen broadleaf
113|Closed forest - deciduous needleleaf
114|Closed forest - deciduous broadleaf
115|Closed forest - mixed
116|Closed forest - other
121|Open forest - evergreen needleleaf
122|Open forest - evergreen broadleaf
123|Open forest - deciduous needleleaf
124|Open forest - deciduous broadleaf
125|Open forest - mixed
126|Open forest - other
200|Open sea
""",
    "modis-mcd12q1-061": """\
1|Evergreen needleleaf forests
2|Evergreen broadleaf forests
3|Deciduous needleleaf forests
4|Deciduous broadleaf forests
5|Mixed forests
6|Closed shrublands
7|Open shrublands
8|Woody savannas
9|Savannas
10|Grasslands
11|Permanent wetlands
12|Croplands
13|Urban and built-up lands
14|Cropland / natural vegetation mosaics
15|Snow and ice
16|Barren
17|Water bodies
255|Unclassified
""",
    "dynamicworld": """\
0|Water
1|Trees
2|Grass
3|Flooded vegetation
4|Crops
5|Shrub and scrub
6|Built
7|Bare
8|Snow and ice
""",
}


def _integer_nodata_sentinel(collection):
    """Returns an integer nodata value guaranteed not to collide with any
    of a collection's own real category codes. 0 is nodata for most
    supported collections, but a couple (cop-lc's 0 = "Unknown",
    dynamicworld's 0 = "Water") use 0 as a real class -- checking each
    collection's own CATEGORY_RULES (rather than hardcoding a list of
    which collections happen to do this today) keeps this correct if a
    future collection is added with the same property.
    """
    used_values = set()
    for line in CATEGORY_RULES.get(collection, "").strip().splitlines():
        try:
            used_values.add(int(line.split("|", 1)[0].strip()))
        except ValueError:
            continue
    for candidate in (0, 65535):
        if candidate not in used_values:
            return candidate
    return 65535  # unreachable in practice: no supported collection uses both


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def get_region_center_latlon():
    """Return (lat_center, lon_center, edge_size_m) from the current GRASS region."""
    proj_info = gs.parse_command("g.proj", flags="p", format="shell")
    is_latlong = proj_info.get("proj") in ("ll", "longlat")

    if is_latlong:
        region = gs.parse_command("g.region", flags="p", format="shell")
        n, s = float(region["n"]), float(region["s"])
        e, w = float(region["e"]), float(region["w"])
        lat_center = (n + s) / 2.0
        lon_center = (e + w) / 2.0
        # A degree of longitude covers less ground distance than a
        # degree of latitude away from the equator (by cos(latitude));
        # comparing the two spans' actual metre distances (not their
        # raw degree counts) before taking the max is what actually
        # determines which axis needs the bigger download.
        ns_span_m = abs(n - s) * 111320.0
        ew_span_m = abs(e - w) * 111320.0 * math.cos(math.radians(lat_center))
        edge_size_m = max(ns_span_m, ew_span_m)
    else:
        region = gs.parse_command("g.region", flags="pb", format="shell")
        lat_center = float(region["ll_clat"])
        lon_center = float(region["ll_clon"])
        rows, cols = int(region["rows"]), int(region["cols"])
        nsres, ewres = float(region["nsres"]), float(region["ewres"])
        edge_size_m = max(rows * nsres, cols * ewres)

    return lat_center, lon_center, edge_size_m


def date_str_from_index(da, idx):
    """Return a YYYY or YYYYMMDD string for time index idx.

    Year-based products return NaT for the time coordinate; we fall back to
    the start_datetime coordinate which cubo always populates from the STAC
    item property.
    """
    import numpy as np
    import pandas as pd

    t = np.atleast_1d(da.coords["time"].values)[idx]
    if pd.isnull(t):
        # Use start_datetime coordinate (ISO string like
        # "2021-01-01T00:00:00Z"). xarray squeezes a size-1 "time"
        # dimension's non-dimension coordinates (start_datetime,
        # end_datetime) down to 0-d scalars -- exactly the single
        # STAC item case (e.g. start=end=same year) -- so these can't
        # always be indexed with [idx]; atleast_1d handles both.
        sd = np.atleast_1d(da.coords["start_datetime"].values)[idx]
        return sd[:4]  # just the year
    else:
        return pd.Timestamp(t).strftime("%Y%m%d")


def start_end_from_index(da, idx):
    """Return (start_iso, end_iso) strings for t.register interval registration."""
    import pandas as pd
    import numpy as np

    t = np.atleast_1d(da.coords["time"].values)[idx]
    if pd.isnull(t):
        sd = str(np.atleast_1d(da.coords["start_datetime"].values)[idx])[:10]
        ed = str(np.atleast_1d(da.coords["end_datetime"].values)[idx])[:10]
        return sd, ed
    else:
        ts = pd.Timestamp(t)
        return ts.strftime("%Y-%m-%d %H:%M:%S"), None


def write_band_metadata(map_name, metadata_dict, metadata_dir=None):
    """Write description.json to cell_misc or a user directory."""
    if metadata_dir is None:
        env = gs.gisenv()
        cell_misc = os.path.join(
            env["GISDBASE"], env["LOCATION_NAME"], env["MAPSET"], "cell_misc"
        )
        json_path = os.path.join(cell_misc, map_name, "description.json")
    else:
        json_path = os.path.join(metadata_dir, map_name, "description.json")

    os.makedirs(os.path.dirname(json_path), exist_ok=True)
    with open(json_path, "w") as fh:
        json.dump(metadata_dict, fh, indent=2)


def apply_color_table(map_name, collection):
    """Apply the collection-specific color table using r.colors rules."""
    rules = COLOR_RULES.get(collection)
    if not rules:
        return
    gs.write_command(
        "r.colors", map=map_name, rules="-", stdin=rules, quiet=True
    )


def apply_categories(map_name, collection):
    """Set class labels on a raster using r.category."""
    cats = CATEGORY_RULES.get(collection)
    if not cats:
        return
    gs.write_command(
        "r.category", map=map_name, separator="pipe", rules="-",
        stdin=cats, quiet=True
    )


def import_band_to_grass(band_array_2d, map_name, crs_str, transform, collection=None):
    """Write a 2-D array to a temp GeoTIFF and import into GRASS via r.import."""
    import numpy as np
    import rasterio
    from rasterio.crs import CRS

    tmp_path = gs.tempfile(create=False) + ".tif"
    try:
        arr = (
            band_array_2d.values
            if hasattr(band_array_2d, "values")
            else np.asarray(band_array_2d)
        )
        # cubo/rioxarray return float64 regardless of the source
        # asset's own dtype (confirmed empirically: ESA WorldCover's
        # class codes -- genuinely integer land cover categories --
        # come back as float64), so checking arr.dtype for "is this
        # integer data" never matches real data; checking whether the
        # actual finite values are integer-valued is what distinguishes
        # a categorical land-cover band (class codes, always whole
        # numbers) from a genuinely continuous one (e.g. cop-lc's
        # coverfraction bands, dynamicworld's per-class probabilities).
        finite_mask = np.isfinite(arr)
        is_categorical = finite_mask.any() and bool(
            np.all(np.mod(arr[finite_mask], 1) == 0)
            and np.all(np.abs(arr[finite_mask]) < 65535)
        )
        if is_categorical:
            # 0 is nodata for most supported collections, but a couple
            # (cop-lc's 0 = "Unknown", dynamicworld's 0 = "Water") use
            # 0 as a real class -- _integer_nodata_sentinel picks a
            # value guaranteed not to collide with whichever collection
            # this is, rather than assuming 0 is always safe.
            nodata_val = _integer_nodata_sentinel(collection)
            arr = np.where(finite_mask, arr, nodata_val).astype(np.uint16)
            dtype_str = "uint16"
        else:
            arr = np.where(finite_mask, arr, np.nan).astype(np.float32)
            nodata_val = float("nan")
            dtype_str = "float32"

        epsg_int = int(float(crs_str.replace("EPSG:", "")))
        crs_obj = CRS.from_epsg(epsg_int)
        height, width = arr.shape

        with rasterio.open(
            tmp_path, "w",
            driver="GTiff", height=height, width=width,
            count=1, dtype=dtype_str,
            crs=crs_obj, transform=transform, nodata=nodata_val,
        ) as dst:
            dst.write(arr, 1)

        gs.run_command(
            "r.import", input=tmp_path, output=map_name,
            extent="region", overwrite=True, quiet=True,
        )
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main():
    try:
        import numpy as np
        import pandas as pd
        from rasterio.transform import Affine
    except ImportError as e:
        gs.fatal(
            f"Required Python library not found: {e}. "
            "Install numpy, pandas, and rasterio."
        )

    collection = options["collection"]
    start = options["start"]
    end = options["end"]
    bands_raw = options["bands"]
    resolution_opt = int(options["resolution"])
    output_prefix = options["output"]
    stac_url = options["stac"]
    strds_name = options["strds"] if options["strds"] else None
    metadata_dir = options["metadata"] if options["metadata"] else None

    use_gee = flags["g"]
    apply_colors = flags["c"]
    write_json = flags["j"]
    list_only = flags["l"]
    print_region = flags["p"]
    do_metadata = write_json or (metadata_dir is not None)

    # Normalise start/end to YYYY-MM-DD
    if len(start) == 4:
        start = f"{start}-01-01"
    if len(end) == 4:
        end = f"{end}-12-31"

    # Resolve bands
    col_defaults = COLLECTION_DEFAULTS.get(collection, {})
    if bands_raw:
        bands = [b.strip() for b in bands_raw.split(",") if b.strip()]
    else:
        bands = col_defaults.get("bands", ["data"])

    # Resolve resolution
    resolution = resolution_opt if resolution_opt > 0 else col_defaults.get("resolution", 10)

    # GEE requirement check
    gee_required = col_defaults.get("gee_required", False)
    if gee_required and not use_gee:
        gs.fatal(
            f"Collection '{collection}' requires Google Earth Engine. "
            "Add the -g flag and ensure earthengine-api is authenticated."
        )

    # cubo may need a different collection ID (e.g. GEE asset path vs friendly name)
    cubo_collection = col_defaults.get("cubo_collection", collection)

    # GEE warning for unknown collection names
    if use_gee and not gee_required and collection in COLLECTION_DEFAULTS:
        gs.message(
            "Note: GEE asset IDs differ from Planetary Computer collection names. "
            "If the download fails, override 'collection' with the GEE asset ID."
        )

    # Region
    gs.message("Determining region centre and extent…")
    try:
        lat, lon, edge_size_m = get_region_center_latlon()
    except Exception as e:
        gs.fatal(f"Failed to determine region parameters: {e}")

    gs.message(
        f"Region centre: lat={lat:.4f}, lon={lon:.4f}, "
        f"approximate edge={edge_size_m:.0f} m"
    )

    if print_region:
        gs.message(
            f"lat={lat}, lon={lon}, edge_size_m={edge_size_m}, resolution={resolution}"
        )
        return 0

    # Download
    try:
        import cubo
    except ImportError:
        gs.fatal("The 'cubo' Python library is required. Install: pip install cubo")

    edge_size = int(round(edge_size_m / resolution))
    if edge_size < 2:
        edge_size = 2
    if edge_size % 2 != 0:
        edge_size += 1

    gs.message(
        f"Downloading '{collection}' from {'GEE' if use_gee else stac_url} …"
    )
    if cubo_collection != collection:
        gs.message(f"  (cubo collection: {cubo_collection})")
    gs.message(f"  Bands      : {', '.join(bands)}")
    gs.message(f"  Period     : {start} → {end}")
    gs.message(f"  Resolution : {resolution} m  Edge: {edge_size} px")

    try:
        kwargs = dict(
            lat=lat, lon=lon,
            collection=cubo_collection,
            start_date=start, end_date=end,
            bands=bands,
            edge_size=edge_size, units="px",
            resolution=float(resolution),
            gee=use_gee,
        )
        if not use_gee:
            kwargs["stac"] = stac_url
        # cubo.create() alone is a lightweight STAC item query: the
        # returned DataArray is dask-backed (lazy) and its time/date
        # coordinates are already populated from STAC item metadata,
        # with no pixel data actually transferred yet -- confirmed
        # empirically (create() completes in ~1s regardless of edge
        # size). Actual pixel download only happens at da.compute()
        # below, which -l must never reach.
        da = cubo.create(**kwargs)
    except Exception as e:
        gs.fatal(f"Failed to query data cube: {e}")

    n_items = da.coords["time"].size
    if n_items == 0:
        gs.message("No items found for the given parameters. Exiting.")
        return 0

    # Deduplicate by date string (group overlapping tiles by year/date)
    date_strings = [date_str_from_index(da, i) for i in range(n_items)]
    unique_dates = list(dict.fromkeys(date_strings))

    if list_only:
        gs.message("Available years / dates:")
        for d in unique_dates:
            print(d)
        return 0

    gs.message(f"Found {n_items} item(s), {len(unique_dates)} unique date(s).")
    gs.verbose("Computing data cube (downloading data)…")
    try:
        da = da.compute()
    except Exception as e:
        gs.fatal(f"Failed to download data cube: {e}")

    gs.message(f"Unique dates: {', '.join(unique_dates)}")

    # CRS and transform
    epsg = da.attrs.get("epsg", 4326)
    crs_str = f"EPSG:{epsg}"
    gs.verbose(f"Data CRS: {crs_str}")

    x = da.coords["x"].values
    y = da.coords["y"].values
    x_res = float(x[1] - x[0])
    y_res = float(y[1] - y[0])
    transform = Affine(
        x_res, 0, float(x[0]) - x_res / 2.0,
        0, y_res, float(y[0]) - y_res / 2.0,
    )

    # Ensure region resolution compatible with r.import / r.proj
    proj_info = gs.parse_command("g.proj", flags="p", format="shell")
    if proj_info.get("proj") in ("ll", "longlat"):
        # A degree of longitude covers less ground distance than a
        # degree of latitude away from the equator (by cos(latitude)):
        # using the same degree step for both axes would make the
        # actual east-west pixel size coarser than resolution=
        # requests (e.g. ~33% coarser at 47 deg N for a nominal 10m).
        nsres_deg = resolution / 111320.0
        ewres_deg = resolution / (111320.0 * math.cos(math.radians(lat)))
        gs.run_command("g.region", nsres=nsres_deg, ewres=ewres_deg)

    # Import loop
    imported_total = 0
    # band → list of (map_name, start_iso, end_iso)  for STRDS registration
    band_registry = {str(b): [] for b in da.coords["band"].values}

    for date_str in unique_dates:
        indices = [i for i, d in enumerate(date_strings) if d == date_str]

        # Mosaic overlapping tiles for same year/date. Land cover class
        # codes are categorical (e.g. ESA WorldCover's 10 = tree cover,
        # 40 = cropland) -- averaging two tiles' class codes produces
        # a class that doesn't exist (mean of 10 and 40 is 25, not a
        # real category), so this is a priority overlay (first tile's
        # valid pixels win; later tiles only fill in gaps the earlier
        # ones left as nodata), never a pixel-wise mean.
        if len(indices) == 1:
            da_date = da.isel(time=indices[0])
        else:
            gs.verbose(f"  {date_str}: mosaicking {len(indices)} tile(s)…")
            da_date = da.isel(time=indices[0])
            for i in indices[1:]:
                da_date = da_date.combine_first(da.isel(time=i))

        # Derive temporal interval for STRDS and r.timestamp
        start_iso, end_iso = start_end_from_index(da, indices[0])

        for j, b in enumerate(da.coords["band"].values):
            band_name = str(b)
            map_name = f"{output_prefix}_{date_str}_{band_name}"

            gs.verbose(f"Importing {map_name} …")
            arr_2d = da_date.isel(band=j)

            try:
                import_band_to_grass(
                    arr_2d, map_name, crs_str, transform, collection=collection
                )
            except Exception as e:
                gs.warning(f"Failed to import {map_name}: {e}")
                continue

            imported_total += 1

            # r.timestamp — use start_iso as point timestamp
            ts_grass = _iso_to_grass_timestamp(start_iso)
            if ts_grass:
                gs.run_command(
                    "r.timestamp", map=map_name, date=ts_grass, quiet=True
                )

            # r.support — source, history, semantic label
            sem_label = col_defaults.get("semantic_label")
            support_args = {
                "map": map_name,
                "source1": "GEE" if use_gee else stac_url,
                "source2": collection,
                "history": (
                    f"collection={collection} band={band_name} "
                    f"date={date_str} epsg={epsg} resolution={resolution}m "
                    f"n_tiles={len(indices)}"
                ),
            }
            if sem_label:
                support_args["semantic_label"] = sem_label
            gs.run_command("r.support", quiet=True, **support_args)

            # Color table and category labels
            if apply_colors:
                apply_color_table(map_name, collection)
                apply_categories(map_name, collection)

            # JSON metadata
            if do_metadata:
                meta = {
                    "collection": collection,
                    "cubo_collection": cubo_collection,
                    "band": band_name,
                    "date": date_str,
                    "start_date": start,
                    "end_date": end,
                    "epsg": int(epsg),
                    "resolution_m": resolution,
                    "stac_endpoint": None if use_gee else stac_url,
                    "gee": use_gee,
                    "n_tiles_mosaicked": len(indices),
                    "central_lat": lat,
                    "central_lon": lon,
                    "temporal_start": start_iso,
                    "temporal_end": end_iso,
                }
                write_band_metadata(map_name, meta, metadata_dir)

            band_registry[band_name].append((map_name, start_iso, end_iso))

    gs.message(f"Done. Imported {imported_total} raster map(s).")

    # STRDS registration
    if strds_name and imported_total > 0:
        gs.message("Creating / extending Space-Time Raster Datasets…")
        try:
            import grass.temporal as tgis
            tgis.init()
        except Exception as e:
            gs.warning(f"Failed to initialise temporal framework: {e}")

        created_strds = []
        for band_name, entries in band_registry.items():
            if not entries:
                continue
            sname = f"{strds_name}_{band_name}"
            try:
                gs.run_command(
                    "t.create",
                    type="strds", temporaltype="absolute",
                    output=sname,
                    title=f"{collection} — {band_name}",
                    description=(
                        f"Imported by r.in.landcover from {collection}, "
                        f"{start} to {end}"
                    ),
                    overwrite=True, quiet=True,
                )
                # Build register file: mapname|start|end  (year intervals)
                reg_lines = []
                for map_name, s_iso, e_iso in entries:
                    if e_iso:
                        reg_lines.append(f"{map_name}|{s_iso}|{e_iso}")
                    else:
                        reg_lines.append(f"{map_name}|{s_iso}")

                reg_file = gs.tempfile(create=False)
                with open(reg_file, "w") as fh:
                    fh.write("\n".join(reg_lines) + "\n")

                gs.run_command(
                    "t.register",
                    type="raster", input=sname,
                    file=reg_file,
                    overwrite=True, quiet=True,
                )
                os.remove(reg_file)
                created_strds.append(sname)
                gs.message(
                    f"  STRDS '{sname}': {len(entries)} map(s) registered."
                )
            except Exception as e:
                gs.warning(f"Failed to create/register STRDS '{sname}': {e}")

        if created_strds:
            gs.message(f"Created {len(created_strds)} STRDS: {', '.join(created_strds)}")

    return 0


def _iso_to_grass_timestamp(iso_str):
    """Convert an ISO date string to the GRASS r.timestamp format.

    'YYYY-MM-DD' → '01 Jan YYYY 00:00:00'
    'YYYY-MM-DD HH:MM:SS' → 'DD Mon YYYY HH:MM:SS'
    Returns None if the string cannot be parsed.
    """
    try:
        import pandas as pd
        ts = pd.Timestamp(iso_str)
        return ts.strftime("%d %b %Y %H:%M:%S")
    except Exception:
        return None


if __name__ == "__main__":
    options, flags = gs.parser()

    try:
        import cubo  # noqa: F401
    except ImportError:
        gs.fatal(
            "The 'cubo' Python library is required but not installed. "
            "Install it with: pip install cubo"
        )

    sys.exit(main())
