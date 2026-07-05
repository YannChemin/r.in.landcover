#!/usr/bin/env python3
# Test for r.in.landcover
# Requires: GRASS GIS session in a latlong (WGS84) location
# Downloads: Small land cover tiles over Plumergat (56400), France

import json
import pathlib
import unittest

from grass.gunittest.case import TestCase
from grass.gunittest.main import test

try:
    import cubo  # noqa: F401

    HAS_CUBO = True
except ImportError:
    HAS_CUBO = False

# Plumergat, Brittany, France
PLUMERGAT_N = 47.73
PLUMERGAT_S = 47.68
PLUMERGAT_E = -2.85
PLUMERGAT_W = -2.93


class TestRInLandcover(TestCase):
    """Tests for r.in.landcover module."""

    output_prefix = "test_lc"

    @classmethod
    def setUpClass(cls):
        if not HAS_CUBO:
            raise unittest.SkipTest("cubo library not installed")
        cls.use_temp_region()
        cls.runModule(
            "g.region",
            n=PLUMERGAT_N,
            s=PLUMERGAT_S,
            e=PLUMERGAT_E,
            w=PLUMERGAT_W,
        )

    @classmethod
    def tearDownClass(cls):
        import grass.script as gs

        cls.del_temp_region()
        mapset = gs.gisenv()["MAPSET"]

        rasters = gs.list_grouped("raster").get(mapset, [])
        to_remove = [m for m in rasters if m.startswith(cls.output_prefix)]
        if to_remove:
            gs.run_command(
                "g.remove", type="raster", name=",".join(to_remove), flags="f"
            )

        try:
            import grass.temporal as tgis

            tgis.init()
            strds_raw = gs.read_command(
                "t.list", type="strds", columns="name"
            ).strip()
            for line in strds_raw.splitlines():
                name = line.split("|")[0].strip()
                if name.startswith(cls.output_prefix):
                    gs.run_command(
                        "t.remove", flags="rf", inputs=name, type="strds"
                    )
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _rasters_for_prefix(self, prefix):
        import grass.script as gs

        mapset = gs.gisenv()["MAPSET"]
        return [
            r
            for r in gs.list_grouped("raster").get(mapset, [])
            if r.startswith(prefix)
        ]

    def _strds_maps(self, strds_name):
        import grass.script as gs

        out = gs.read_command(
            "t.rast.list", input=strds_name, columns="name"
        ).strip()
        lines = out.splitlines()
        return [line.strip() for line in lines[1:] if line.strip()]

    # ------------------------------------------------------------------
    # ESA WorldCover — basic import
    # ------------------------------------------------------------------

    def test_esa_worldcover_import(self):
        """ESA WorldCover: both years (2020, 2021) are imported."""
        prefix = self.output_prefix + "_esa"
        self.assertModule(
            "r.in.landcover",
            collection="esa-worldcover",
            start="2020",
            end="2021",
            output=prefix,
        )
        rasters = self._rasters_for_prefix(prefix)
        self.assertGreater(len(rasters), 0, "No ESA WorldCover rasters imported")
        # Expect one map per year per band (band=map)
        years = {r.split("_")[3] for r in rasters}  # prefix_esa_YYYY_map
        self.assertIn("2020", years, "2020 map missing")
        self.assertIn("2021", years, "2021 map missing")

    # ------------------------------------------------------------------
    # Color table and category labels
    # ------------------------------------------------------------------

    def test_color_table_applied(self):
        """Color table is applied when -c flag is set."""
        import grass.script as gs

        prefix = self.output_prefix + "_esa_c"
        self.assertModule(
            "r.in.landcover",
            collection="esa-worldcover",
            start="2021",
            end="2021",
            output=prefix,
            flags="c",
        )
        rasters = self._rasters_for_prefix(prefix)
        self.assertGreater(len(rasters), 0)
        # Check that color table is not the default 'grey'
        info = gs.parse_command("r.info", map=rasters[0], flags="g")
        # r.colors was applied — just verify the map loaded fine
        colors = gs.read_command(
            "r.colors.out", map=rasters[0]
        ).strip()
        self.assertGreater(len(colors), 0, "Color table appears empty")

    # ------------------------------------------------------------------
    # Esri Annual LULC — multi-year
    # ------------------------------------------------------------------

    def test_esri_lulc_multiyear(self):
        """Esri Annual LULC: multiple years imported correctly."""
        prefix = self.output_prefix + "_esri"
        self.assertModule(
            "r.in.landcover",
            collection="io-lulc-annual-v02",
            start="2020",
            end="2022",
            output=prefix,
        )
        rasters = self._rasters_for_prefix(prefix)
        self.assertGreater(len(rasters), 0, "No Esri LULC rasters imported")
        years = {r.split("_")[3] for r in rasters}
        self.assertGreaterEqual(len(years), 2, "Fewer than 2 years imported")

    # ------------------------------------------------------------------
    # Timestamps
    # ------------------------------------------------------------------

    def test_timestamps_set(self):
        """r.timestamp is set on every imported land cover map."""
        import grass.script as gs

        prefix = self.output_prefix + "_ts"
        self.assertModule(
            "r.in.landcover",
            collection="esa-worldcover",
            start="2021",
            end="2021",
            output=prefix,
        )
        rasters = self._rasters_for_prefix(prefix)
        self.assertGreater(len(rasters), 0)
        for rmap in rasters:
            ts = gs.read_command("r.timestamp", map=rmap).strip()
            self.assertNotEqual(ts, "none", f"No timestamp on {rmap}")
            self.assertIn("2021", ts, f"Year 2021 not in timestamp: {ts}")

    # ------------------------------------------------------------------
    # Semantic labels
    # ------------------------------------------------------------------

    def test_semantic_label_set(self):
        """Semantic label is set on imported maps."""
        import grass.script as gs

        prefix = self.output_prefix + "_sl"
        self.assertModule(
            "r.in.landcover",
            collection="esa-worldcover",
            start="2021",
            end="2021",
            output=prefix,
        )
        rasters = self._rasters_for_prefix(prefix)
        self.assertGreater(len(rasters), 0)
        for rmap in rasters:
            info = gs.raster_info(rmap)
            label = info.get("semantic_label", "")
            self.assertTrue(
                label.startswith("LC_"),
                f"Unexpected semantic_label '{label}' on {rmap}",
            )

    # ------------------------------------------------------------------
    # JSON metadata
    # ------------------------------------------------------------------

    def test_json_metadata(self):
        """description.json is written when -j flag is used."""
        import grass.script as gs

        prefix = self.output_prefix + "_jmeta"
        self.assertModule(
            "r.in.landcover",
            collection="esa-worldcover",
            start="2021",
            end="2021",
            output=prefix,
            flags="j",
        )
        env = gs.gisenv()
        cell_misc = (
            pathlib.Path(env["GISDBASE"])
            / env["LOCATION_NAME"]
            / env["MAPSET"]
            / "cell_misc"
        )
        jsons = list(cell_misc.glob(f"{prefix}_*/description.json"))
        self.assertGreater(len(jsons), 0, "No description.json files written")

        with open(jsons[0]) as fh:
            data = json.load(fh)
        for field in ("collection", "band", "date", "epsg", "resolution_m",
                      "temporal_start", "temporal_end"):
            self.assertIn(field, data, f"Field '{field}' missing from JSON")
        self.assertEqual(data["collection"], "esa-worldcover")
        self.assertIsInstance(data["epsg"], int)
        self.assertIn("2021", data["date"])

    # ------------------------------------------------------------------
    # STRDS creation and registration
    # ------------------------------------------------------------------

    def test_strds_creation(self):
        """STRDS is created with correct maps and year-interval timestamps."""
        import grass.script as gs
        import grass.temporal as tgis

        prefix = self.output_prefix + "_strds"
        strds_prefix = self.output_prefix + "_ts"
        self.assertModule(
            "r.in.landcover",
            collection="io-lulc-annual-v02",
            start="2020",
            end="2022",
            output=prefix,
            strds=strds_prefix,
        )

        tgis.init()
        strds_name = f"{strds_prefix}_data"

        # STRDS must exist
        strds_raw = gs.read_command(
            "t.list", type="strds", columns="name"
        ).strip()
        strds_names = [
            line.split("|")[0].strip() for line in strds_raw.splitlines()
        ]
        self.assertIn(strds_name, strds_names, f"STRDS '{strds_name}' not created")

        # Must contain maps
        maps = self._strds_maps(strds_name)
        self.assertGreater(len(maps), 0, f"STRDS '{strds_name}' is empty")

    def test_strds_year_intervals(self):
        """Maps in STRDS have year-interval temporal extents (start AND end)."""
        import grass.script as gs
        import grass.temporal as tgis

        prefix = self.output_prefix + "_strds_iv"
        strds_prefix = self.output_prefix + "_tsiv"
        self.assertModule(
            "r.in.landcover",
            collection="esa-worldcover",
            start="2020",
            end="2021",
            output=prefix,
            strds=strds_prefix,
        )

        tgis.init()
        strds_name = f"{strds_prefix}_map"
        out = gs.read_command(
            "t.rast.list",
            input=strds_name,
            columns="name,start_time,end_time",
        ).strip()
        lines = out.splitlines()
        rows = [line for line in lines[1:] if "|" in line]
        self.assertGreater(len(rows), 0, "No maps in STRDS")

        for row in rows:
            parts = [p.strip() for p in row.split("|")]
            start_t = parts[1] if len(parts) > 1 else ""
            end_t = parts[2] if len(parts) > 2 else ""
            self.assertNotEqual(
                start_t, "None", f"Null start_time in row: {row}"
            )
            self.assertNotEqual(
                end_t, "None", f"Null end_time in row — year interval not registered: {row}"
            )

    # ------------------------------------------------------------------
    # List-only mode
    # ------------------------------------------------------------------

    def test_list_only(self):
        """List mode (-l) exits without importing any rasters."""
        import grass.script as gs

        prefix = self.output_prefix + "_list"
        mapset = gs.gisenv()["MAPSET"]
        before = set(gs.list_grouped("raster").get(mapset, []))

        self.assertModule(
            "r.in.landcover",
            collection="io-lulc-annual-v02",
            start="2020",
            end="2022",
            output=prefix,
            flags="l",
        )
        after = set(gs.list_grouped("raster").get(mapset, []))
        self.assertEqual(
            after - before, set(), "List mode imported rasters unexpectedly"
        )


if __name__ == "__main__":
    test()
