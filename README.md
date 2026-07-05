# r.in.landcover

A [GRASS GIS](https://grass.osgeo.org/) addon that downloads and
imports land cover / land use classification rasters directly into the
current mapset using the
[cubo](https://github.com/ESDS-Leipzig/cubo) Python library — from
**Microsoft Planetary Computer** (default, no account needed) or
**Google Earth Engine** (credentials required).

```
g.region n=47.73 s=47.68 e=-2.85 w=-2.93

r.in.landcover collection=esa-worldcover \
  start=2020 end=2021 \
  output=lc_plumergat flags=c
```

## Why

Land cover classification is a common ancillary input in hydrology,
ecology, and climate modelling. The products below are globally
consistent, updated regularly, and freely available — but they require
navigating multiple STAC catalogs, handling year-based temporal
metadata (most products are annual composites and return `NaT` instead
of a point timestamp), and reprojecing tiles to the current GRASS
region. This module hides all of that: point it at a region and a date
range, and it returns correctly projected, timestamped GRASS rasters
ready for analysis or TGRASS workflows.

## Supported collections

| Collection ID | Product | Resolution | Period | Backend |
|---|---|---|---|---|
| `esa-worldcover` | ESA WorldCover | 10 m | 2020–2021 | Planetary Computer |
| `io-lulc-annual-v02` | Esri Annual LULC 9-class V2 | 10 m | 2017–2023 | Planetary Computer |
| `io-lulc-9-class` | Esri Annual LULC 9-class V1 | 10 m | 2017–2022 | Planetary Computer |
| `io-lulc` | Esri Land Cover 10-class | 10 m | 2017–2021 | Planetary Computer |
| `cop-lc` | Copernicus Global Land Cover (CGLS-LC100) | 100 m | 2015–2019 | Planetary Computer |
| `modis-mcd12q1-061` | MODIS MCD12Q1 Land Cover Type | 500 m | 2001–present | Planetary Computer |
| `nrcan-landcover` | Land Cover of Canada | 30 m | 2015–2020 | Planetary Computer |
| `drcog-lulc` | Denver Regional LULC | 1 m | 2018–2020 | Planetary Computer |
| `dynamicworld` | Google Dynamic World | 10 m | 2015–present | GEE only (`-g`) |

## How it works

The module reads the current computational region to determine the
centre coordinates (reprojected to WGS84 if needed) and the download
extent. The data cube is fetched via `cubo`, sliced into individual
bands, written to a temporary GeoTIFF, and imported with `r.import`
(`extent=region`) so reprojection and clipping happen automatically.

### Output naming

`{output}_{date}_{band}` — where `{date}` is `YYYY` for annual
products or `YYYYMMDD` for sub-annual ones, and `{band}` is the asset
name (e.g. `map`, `data`, `LC_Type1`, `label`).

Example: `lc_2021_map` for ESA WorldCover 2021.

### Temporal metadata

Most land cover products are annual composites whose STAC items carry
`start_datetime` / `end_datetime` instead of a point `datetime`.
The module extracts the year from `start_datetime` for map naming, sets
`r.timestamp` to the year start (`01 Jan YYYY 00:00:00`), and registers
STRDS entries with full year intervals (`|YYYY-01-01|YYYY+1-01-01`) so
that `t.rast.series` and `t.rast.algebra` treat them correctly.

### Mosaicking

When the requested region spans multiple STAC tiles for the same year,
tiles are mosaicked using a pixel-wise mean of valid values before
import.

### Color tables and category labels

`-c` applies the official product legend via `r.colors` and class name
labels via `r.category`.

## Options

| Option / flag | Description |
|---|---|
| `collection` | Land cover collection to download (see table above) |
| `start`, `end` | Date range (`YYYY` or `YYYY-MM-DD`) |
| `bands` | Asset/band names (default: auto-detected per collection) |
| `resolution` | Spatial resolution in metres (0 = collection default) |
| `output` | Prefix for output raster map names |
| `stac` | Custom STAC endpoint (Planetary Computer backend) |
| `strds` | Create / extend a Space-Time Raster Dataset (one per band) |
| `metadata` | Directory for per-map `description.json` metadata files |
| `-g` | Use Google Earth Engine instead of Planetary Computer |
| `-c` | Apply collection-specific color table and category labels |
| `-j` | Write metadata JSON to `$MAPSET/cell_misc/<map>/description.json` |
| `-l` | List available years/dates and exit, no download |
| `-p` | Print resolved region info and exit |

## STRDS example

```sh
r.in.landcover collection=io-lulc-annual-v02 \
  start=2017 end=2023 \
  output=lc_esri strds=lc_esri_ts flags=c

t.rast.list input=lc_esri_ts_data
t.rast.series input=lc_esri_ts_data output=lc_mode method=mode
```

## Dynamic World (GEE)

```sh
# Requires: pip install earthengine-api && earthengine authenticate
r.in.landcover collection=dynamicworld \
  start=2023-06-01 end=2023-08-31 \
  output=lc_dw strds=lc_dw_ts flags=gc

# Per-class probability layers
r.in.landcover collection=dynamicworld \
  start=2023-07-01 end=2023-07-31 \
  bands=trees,crops,built \
  output=lc_dw_proba flags=g
```

## Requirements

```
pip install cubo rasterio rioxarray
```

For Google Earth Engine support:

```
pip install earthengine-api
earthengine authenticate
```

**PROJ ≥ 7.0 is required.** This module writes GeoTIFFs whose CRS is
resolved via `rasterio.crs.CRS.from_epsg()`, which needs the `proj.db`
authority database introduced in PROJ 6 and stabilized in PROJ 7.
PROJ 9.x, Rasterio ≥ 1.3, and GDAL ≥ 3.5 are recommended. Check with:

```
proj --version
python3 -c "import pyproj; print(pyproj.proj_version_str)"
```

## Install

```
g.extension extension=r.in.landcover url=https://github.com/YannChemin/r.in.landcover
```

## Testing

```
testsuite/test_r_in_landcover.py
```

Downloads small real land cover tiles over Plumergat (56400, France)
from Planetary Computer to confirm the download → import → color table
→ STRDS pipeline works end-to-end. Skipped automatically if `cubo`
isn't installed; requires a WGS84/latlong GRASS location and live
network access.

## License

Public domain — see [LICENSE](LICENSE) (Unlicense).

## References

- Zanaga et al. (2022). *ESA WorldCover 10 m 2021 v200.*
  [doi:10.5281/zenodo.7254221](https://doi.org/10.5281/zenodo.7254221)
- Buchhorn et al. (2020). *Copernicus Global Land Cover Layers — Collection 3.*
  Remote Sensing 12(6):1044.
  [doi:10.3390/rs12061044](https://doi.org/10.3390/rs12061044)
- Friedl & Sulla-Menashe (2022). *MODIS/Terra+Aqua Land Cover Type Yearly
  L3 Global 500m SIN Grid V061.* NASA EOSDIS LPDAAC.
  [doi:10.5067/MODIS/MCD12Q1.061](https://doi.org/10.5067/MODIS/MCD12Q1.061)
- Brown et al. (2022). *Dynamic World, Near real-time global 10 m land use
  land cover mapping.* Scientific Data 9:251.
  [doi:10.1038/s41597-022-01307-4](https://doi.org/10.1038/s41597-022-01307-4)
- Karra et al. (2021). *Global land use / land cover with Sentinel-2 and
  deep learning.* IGARSS 2021.
- [cubo documentation](https://github.com/ESDS-Leipzig/cubo)
- [Microsoft Planetary Computer STAC](https://planetarycomputer.microsoft.com/api/stac/v1)

## See also

- [r.in.sentinel](https://github.com/YannChemin/r.in.sentinel) — Sentinel-2
  imagery importer from the same ecosystem
- [t.in.era5](https://github.com/YannChemin/t.in.era5) — ERA5(-Land)
  reanalysis importer
- [r.in.dem](https://github.com/YannChemin/r.in.dem) — Copernicus DEM
  importer
- [r.hydro.hbv](https://github.com/YannChemin/r.hydro.hbv) — HBV
  hydrological model these importers feed
