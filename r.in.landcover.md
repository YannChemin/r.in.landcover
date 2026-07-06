## DESCRIPTION

*r.in.landcover* downloads and imports land cover / land use raster
products into the current GRASS GIS mapset using the
[cubo](https://github.com/ESDS-Leipzig/cubo) Python library. Data is
fetched from **Microsoft Planetary Computer** (default, no credentials
required) or **Google Earth Engine** (**-g** flag, credentials
required).

The module reads the current computational region to determine the
centre coordinates and download extent. Both latlong and projected
locations are supported. Each year or date is imported as an individual
raster map; optional STRDS creation and collection-specific color
tables are supported.

### Output naming

Raster maps are named `{output}_{date}_{band}`, where `{date}` is
`YYYY` for annual products or `YYYYMMDD` for sub-annual products, and
`{band}` is the asset name (e.g. `map`, `data`, `landcover`).

Example: `landcover_2021_map` for ESA WorldCover 2021.

### Supported collections

| Collection ID | Product | Resolution | Period | Backend |
| ------------- | ------- | ---------- | ------ | ------- |
| `esa-worldcover` | ESA WorldCover | 10 m | 2020–2021 | Planetary Computer |
| `io-lulc-annual-v02` | Esri Annual LULC 9-class V2 | 10 m | 2017–2023 | Planetary Computer |
| `io-lulc-9-class` | Esri Annual LULC 9-class V1 | 10 m | 2017–2022 | Planetary Computer |
| `io-lulc` | Esri Land Cover 10-class | 10 m | 2017–2021 | Planetary Computer |
| `nrcan-landcover` | Land Cover of Canada | 30 m | 2015–2020 | Planetary Computer |
| `drcog-lulc` | Denver Regional LULC | 1 m | 2018–2020 | Planetary Computer |
| `cop-lc` | Copernicus Global Land Cover (CGLS-LC100) | 100 m | 2015–2019 | Planetary Computer |
| `modis-mcd12q1-061` | MODIS MCD12Q1 Land Cover Type | 500 m | 2001–present | Planetary Computer |
| `dynamicworld` | Google Dynamic World | 10 m | 2015–present | **GEE only** (-g) |

## NOTES

### Year-based temporal handling

Most land cover products are annual composites. Their STAC items do not
carry a point `datetime`, only a `start_datetime` / `end_datetime`
interval (e.g. `2021-01-01` / `2021-12-31`). The module uses
`start_datetime` to derive the year string used in map names, and
registers maps in the STRDS with their full year interval so that
temporal tools such as `t.rast.series` treat them correctly.

The `r.timestamp` metadata on each map is set to the year start
(`01 Jan YYYY 00:00:00`).

### Mosaicking

When the requested region spans multiple STAC tiles for the same year,
the module downloads all overlapping tiles and mosaics them by
**priority overlay** (first tile's valid pixels win; later tiles only
fill in gaps the earlier ones left as nodata) -- not a pixel-wise
average. Land cover class codes are categorical (e.g. ESA WorldCover's
`10` = tree cover, `40` = cropland): averaging two class codes
produces a class that doesn't exist (mean of `10` and `40` is `25`,
not a real category), so overlapping tiles are combined by which one
actually has data at each pixel, never by arithmetic mean.

### Latitude-corrected sizing and resolution

A degree of longitude covers less ground distance than a degree of
latitude away from the equator (by a factor of `cos(latitude)`). The
module accounts for this both when sizing the downloaded cube (so the
requested area actually covers the current region's east-west extent,
not less) and when setting the region's resolution for latlong
projects (so **resolution**, given in metres, converts to the correct
east-west degree step, not the same step used for north-south).

### Color tables and category labels

With the **-c** flag the module applies a collection-specific color
table (`r.colors`) and class label table (`r.category`) after each
import. The color schemes follow the official product legend for each
dataset.

#### ESA WorldCover classes

| Value | Class |
| ----- | ----- |
| 10 | Tree cover |
| 20 | Shrubland |
| 30 | Grassland |
| 40 | Cropland |
| 50 | Built-up |
| 60 | Bare / sparse vegetation |
| 70 | Snow and ice |
| 80 | Permanent water bodies |
| 90 | Herbaceous wetland |
| 95 | Mangroves |
| 100 | Moss and lichen |

#### Copernicus Global Land Cover (cop-lc) — discrete_classification

| Value | Class |
| ----- | ----- |
| 0 | Unknown |
| 20 | Shrubs |
| 30 | Herbaceous vegetation |
| 40 | Cultivated / agriculture |
| 50 | Urban / built up |
| 60 | Bare / sparse vegetation |
| 70 | Snow and ice |
| 80 | Permanent water bodies |
| 90 | Herbaceous wetland |
| 100 | Moss and lichen |
| 111–116 | Closed forest (subtypes) |
| 121–126 | Open forest (subtypes) |
| 200 | Open sea |

Note: unlike every other supported collection, class `0` ("Unknown")
is a real, meaningful category here -- the module uses a nodata
sentinel that can't collide with any supported collection's own
category values (rather than `0`) so these pixels round-trip
correctly instead of being masked out as missing data.

Additional Copernicus LC bands (specify with `bands=`): `forest_type`,
`bare-coverfraction`, `urban-coverfraction`, `crops-coverfraction`,
`grass-coverfraction`, `shrubs-coverfraction`, `water-permanent-coverfraction`,
`water-seasonal-coverfraction`, `snow-coverfraction`, `moss-coverfraction`,
`discrete_classification-proba`.

#### MODIS MCD12Q1 (modis-mcd12q1-061) — LC_Type1 (IGBP)

| Value | Class |
| ----- | ----- |
| 1 | Evergreen needleleaf forests |
| 2 | Evergreen broadleaf forests |
| 3 | Deciduous needleleaf forests |
| 4 | Deciduous broadleaf forests |
| 5 | Mixed forests |
| 6 | Closed shrublands |
| 7 | Open shrublands |
| 8 | Woody savannas |
| 9 | Savannas |
| 10 | Grasslands |
| 11 | Permanent wetlands |
| 12 | Croplands |
| 13 | Urban and built-up lands |
| 14 | Cropland / natural vegetation mosaics |
| 15 | Snow and ice |
| 16 | Barren |
| 17 | Water bodies |
| 255 | Unclassified |

Other MODIS MCD12Q1 classification schemes available via `bands=`:
`LC_Type2` (UMD), `LC_Type3` (LAI/FPAR), `LC_Type4` (BGC),
`LC_Type5` (Plant Functional Types), `LW` (land/water mask).

#### Dynamic World (dynamicworld) — label  *(GEE only)*

| Value | Class |
| ----- | ----- |
| 0 | Water |
| 1 | Trees |
| 2 | Grass |
| 3 | Flooded vegetation |
| 4 | Crops |
| 5 | Shrub and scrub |
| 6 | Built |
| 7 | Bare |
| 8 | Snow and ice |

Dynamic World also provides per-class probability bands (0–1 float):
`water`, `trees`, `grass`, `flooded_vegetation`, `crops`,
`shrub_and_scrub`, `built`, `bare`, `snow_and_ice`.

#### Esri LULC 9-class (io-lulc-annual-v02 / io-lulc-9-class)

| Value | Class |
| ----- | ----- |
| 1 | Water |
| 2 | Trees |
| 4 | Flooded vegetation |
| 5 | Crops |
| 7 | Built area |
| 8 | Bare ground |
| 9 | Snow / ice |
| 10 | Clouds |
| 11 | Rangeland |

### Space-Time Raster Dataset (STRDS)

When the **strds** option is provided the module creates one STRDS per
downloaded band and registers all maps as year intervals using a
`t.register` file (`mapname|start|end`). This makes annual land cover
maps directly usable with TGRASS tools for change analysis:

```sh
t.rast.list input=lc_ts_map
t.rast.series input=lc_ts_map output=lc_mode method=mode
```

### Listing available years

With **-l** the module prints available year(s) within the requested
period and exits without downloading or importing anything.

## REQUIREMENTS

```sh
pip install cubo rasterio rioxarray
```

For GEE support:

```sh
pip install earthengine-api
earthengine authenticate
```

### PROJ version warning

**PROJ ≥ 7.0 is required.** This module writes GeoTIFFs whose CRS is
resolved from an EPSG code via `rasterio.crs.CRS.from_epsg()`, which
requires the `proj.db` SQLite authority database introduced in PROJ 6
and stabilised in PROJ 7. PROJ 9.x (current) is recommended, together
with Rasterio ≥ 1.3 and GDAL ≥ 3.5.

```sh
proj --version
python3 -c "import pyproj; print(pyproj.proj_version_str)"
```

## EXAMPLES

### Download ESA WorldCover for both available years

```sh
g.region n=47.73 s=47.68 e=-2.85 w=-2.93
r.in.landcover collection=esa-worldcover \
    start=2020 end=2021 \
    output=lc flags=c
# Creates: lc_2020_map, lc_2021_map with official color table
```

### Download all Esri Annual LULC into a STRDS

```sh
r.in.landcover collection=io-lulc-annual-v02 \
    start=2017 end=2023 \
    output=lc_esri strds=lc_esri_ts flags=c
t.rast.list input=lc_esri_ts_data
```

### List available years without downloading

```sh
r.in.landcover collection=io-lulc-annual-v02 \
    start=2017 end=2023 output=dummy flags=l
```

### Land Cover of Canada at 30 m

```sh
g.region n=51.1 s=50.9 e=-114.0 w=-114.2
r.in.landcover collection=nrcan-landcover \
    start=2015 end=2020 resolution=30 \
    output=lc_canada flags=c
```

### Write metadata JSON and create STRDS

```sh
r.in.landcover collection=esa-worldcover \
    start=2020 end=2021 \
    output=lc_meta strds=lc_meta_ts flags=cj
```

### Copernicus Global Land Cover (100 m, 2015–2019)

```sh
g.region n=47.73 s=47.68 e=-2.85 w=-2.93
r.in.landcover collection=cop-lc \
    start=2015 end=2019 \
    output=lc_cop strds=lc_cop_ts flags=c
# Also download fractional cover layers
r.in.landcover collection=cop-lc \
    start=2019 end=2019 \
    bands=bare-coverfraction,urban-coverfraction,crops-coverfraction \
    output=lc_cop_frac
```

### MODIS MCD12Q1 land cover time series (500 m, 2001–present)

```sh
r.in.landcover collection=modis-mcd12q1-061 \
    start=2001 end=2023 \
    output=lc_modis strds=lc_modis_ts flags=c
# UMD classification instead of default IGBP (LC_Type1)
r.in.landcover collection=modis-mcd12q1-061 \
    start=2020 end=2020 \
    bands=LC_Type2 output=lc_modis_umd
```

### Dynamic World near-real-time (GEE, 10 m)

```sh
# Requires: earthengine authenticate
r.in.landcover collection=dynamicworld \
    start=2023-06-01 end=2023-08-31 \
    output=lc_dw strds=lc_dw_ts flags=gc
# Download probability bands
r.in.landcover collection=dynamicworld \
    start=2023-07-01 end=2023-07-31 \
    bands=trees,crops,built \
    output=lc_dw_proba flags=g
```

### Use Google Earth Engine backend

```sh
r.in.landcover collection=ESA/WorldCover/v200 \
    start=2021 end=2021 output=lc_gee flags=g
```

## SEE ALSO

*[r.import](r.import.md), [r.colors](r.colors.md),
[r.category](r.category.md), [r.in.sentinel](r.in.sentinel.md),
[t.create](t.create.md), [t.register](t.register.md),
[t.rast.series](t.rast.series.md), [t.rast.algebra](t.rast.algebra.md)*

## REFERENCES

- Zanaga et al. (2022). *ESA WorldCover 10 m 2021 v200.*
  [doi:10.5281/zenodo.7254221](https://doi.org/10.5281/zenodo.7254221)
- Buchhorn et al. (2020). *Copernicus Global Land Cover Layers — Collection 3.*
  Remote Sensing 12(6):1044. [doi:10.3390/rs12061044](https://doi.org/10.3390/rs12061044)
- Friedl & Sulla-Menashe (2022). *MODIS/Terra+Aqua Land Cover Type Yearly L3 Global 500m
  SIN Grid V061.* NASA EOSDIS LPDAAC. [doi:10.5067/MODIS/MCD12Q1.061](https://doi.org/10.5067/MODIS/MCD12Q1.061)
- Brown et al. (2022). *Dynamic World, Near real-time global 10 m land use land cover
  mapping.* Scientific Data 9:251. [doi:10.1038/s41597-022-01307-4](https://doi.org/10.1038/s41597-022-01307-4)
- Karra et al. (2021). *Global land use / land cover with Sentinel-2
  and deep learning.* IGARSS 2021.
- [cubo documentation](https://github.com/ESDS-Leipzig/cubo)
- [Microsoft Planetary Computer STAC](https://planetarycomputer.microsoft.com/api/stac/v1)

## AUTHOR

Yann Chemin
