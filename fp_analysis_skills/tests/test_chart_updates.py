"""Offline tests for the regular-update chart skills (fake WEO Live fetcher, no imf_datatools).

Run from the fp_analysis_skills folder:  python -m unittest discover -s tests -v
"""

from __future__ import annotations

import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fp_analysis import excel_charts, tools, trends  # noqa: E402
from fp_analysis.chart_updates import run_chart_update  # noqa: E402

YEARS = list(range(2018, 2023))
# iso3 -> (debt, interest, overall balance, weight); constant over years unless noted
DATA = {
    "USA": (120.0, 4.0, -6.0, 50.0),
    "DEU": (60.0, 1.0, -1.0, 10.0),
    "JPN": (240.0, 0.5, -3.0, 10.0),
    "CHN": (80.0, 1.5, -7.0, 40.0),
    "BRA": (90.0, 6.0, -8.0, 5.0),
    "IND": (85.0, 5.0, -9.0, 8.0),
    "GHA": (70.0, 7.0, -5.0, 1.0),
}


def weo_long(drop: dict[tuple[str, int], list[str]] | None = None) -> pd.DataFrame:
    """Long WEO Live-like frame. ``drop`` removes some (country, year) indicator values."""
    rows = []
    for iso, (debt, interest, balance, weight) in DATA.items():
        for year in YEARS:
            values = {"GGXWDG_GDP": debt + (year - 2018), "GGEI_GDP": interest, "GGXCNL_GDP": balance,
                      "NGDP_FY_USD": weight, "NGDPD": weight}
            for code, value in values.items():
                if drop and code in drop.get((iso, year), []):
                    continue
                rows.append({"COUNTRY": iso, "INDICATOR": code, "FREQUENCY": "A",
                             "dates": pd.Timestamp(f"{year}-01-01"), "OBS_VALUE": value})
    rows.append({"COUNTRY": "001", "INDICATOR": "GGXWDG_GDP", "FREQUENCY": "A",   # WEO world aggregate
                 "dates": pd.Timestamp("2020-01-01"), "OBS_VALUE": 999.0})
    return pd.DataFrame(rows)


class FakeFetcher:
    def __init__(self, frame: pd.DataFrame):
        self.frame, self.calls = frame, []

    def __call__(self, database, key, start, end):
        self.calls.append((database, key))
        codes = key.split(".")[1].split("+")
        return self.frame[self.frame["INDICATOR"].isin(codes)]


class GroupTests(unittest.TestCase):
    def test_global_and_income_groups(self):
        self.assertEqual(len(trends.resolve_group("Global").members), 197)
        self.assertIn("USA", trends.resolve_group("AE").members)
        em = trends.resolve_group("EM excl. CHN")
        self.assertNotIn("CHN", em.members)
        self.assertEqual(em.label, "EM excl. China")
        world = trends.resolve_group("Global excl. USA, CHN")
        self.assertEqual(len(world.members), 195)

    def test_single_country_and_unknown(self):
        self.assertEqual(trends.resolve_group("USA").label, "United States")
        self.assertEqual(trends.resolve_group("China").members, ["CHN"])
        with self.assertRaises(trends.TrendError):
            trends.resolve_group("Atlantis")


class StatisticsTests(unittest.TestCase):
    def setUp(self):
        fetcher = FakeFetcher(weo_long())
        self.result = trends.global_debt_trend({"groups": ["AE", "USA"]}, fetcher)
        self.fetcher = fetcher

    def test_query_and_years(self):
        self.assertEqual(self.fetcher.calls, [("IMF.RES.WEO:WEO_LIVE", ".GGXWDG_GDP+NGDP_FY_USD.A")])
        self.assertEqual(self.result.params["end_year"], 2022)
        frame = self.result.blocks[0][1]
        self.assertEqual(frame["year"].tolist(), list(range(2000, 2023)))   # empty rows before the data
        self.assertTrue(frame.loc[frame["year"] < 2018, "mean"].isna().all())

    def test_statistics_match_hand_calculation(self):
        frame = self.result.blocks[0][1].set_index("year")
        debt = np.array([120.0, 60.0, 240.0])           # AE members in the data: USA, DEU, JPN
        weights = np.array([50.0, 10.0, 10.0])
        row = frame.loc[2018]
        self.assertAlmostEqual(row["mean"], debt.mean())
        self.assertAlmostEqual(row["weighted_avg"], (debt * weights).sum() / weights.sum())
        self.assertAlmostEqual(row["median"], 120.0)
        self.assertAlmostEqual(row["p25"], np.quantile(debt, 0.25))
        self.assertAlmostEqual(row["interquartile"], np.quantile(debt, 0.75) - np.quantile(debt, 0.25))
        self.assertAlmostEqual(row["10-90th"], np.quantile(debt, 0.9) - np.quantile(debt, 0.1))
        self.assertEqual(self.result.blocks[1][0], "United States")

    def test_coverage_rule_blanks_weighted_average(self):
        # USA (50 of 70 AE weight = 71%) has no debt in 2019 -> AE weighted average left empty that year
        fetcher = FakeFetcher(weo_long(drop={("USA", 2019): ["GGXWDG_GDP"]}))
        result = trends.global_debt_trend({"groups": ["AE"]}, fetcher)
        frame = result.blocks[0][1].set_index("year")
        self.assertTrue(np.isnan(frame.loc[2019, "weighted_avg"]))
        self.assertAlmostEqual(frame.loc[2019, "weight_coverage"], 20 / 70 * 100)
        self.assertAlmostEqual(frame.loc[2019, "mean"], 151.0)          # simple stats still shown
        self.assertFalse(np.isnan(frame.loc[2020, "weighted_avg"]))
        self.assertTrue(any("2019" in warning for warning in result.warnings))
        lower = trends.global_debt_trend({"groups": ["AE"], "min_weight_coverage": 25}, fetcher)
        self.assertFalse(np.isnan(lower.blocks[0][1].set_index("year").loc[2019, "weighted_avg"]))

    def test_missing_indicator_is_reported(self):
        with self.assertRaises(Exception) as context:
            trends.global_debt_trend({"indicator": "NOPE"}, FakeFetcher(weo_long()))
        self.assertIn("NOPE", str(context.exception))


class TemplateTests(unittest.TestCase):
    def test_template_refilled_and_chart_ranges_follow_years(self):
        result = trends.global_debt_trend({"start_year": 2018}, FakeFetcher(weo_long()))
        with tempfile.TemporaryDirectory() as folder:
            path = excel_charts.fill_block_template(result.blocks, Path(folder) / "out.xlsx", notes=["note"])
            with zipfile.ZipFile(path) as book:
                sheet = book.read("xl/worksheets/sheet1.xml").decode()
                chart = book.read("xl/charts/chart1.xml").decode()
                workbook = book.read("xl/workbook.xml").decode()
            from openpyxl import load_workbook
            cells = load_workbook(path)["chart"]
            self.assertEqual(cells["B1"].value, "Global")
            self.assertEqual(cells["N1"].value, "United States")
            self.assertEqual(cells["Z1"].value, "China")
            self.assertEqual(cells["B3"].value, 2018)
            self.assertEqual(cells["B7"].value, 2022)
            self.assertIsNone(cells["B8"].value)
            self.assertAlmostEqual(cells["O3"].value, 120.0)                     # US mean = US value
            self.assertEqual(cells["B9"].value, "note")
        formulas = re.findall(r"<c:f>([^<]+)</c:f>", chart)
        self.assertIn("chart!$D$3:$D$7", formulas)
        self.assertIn("chart!$B$3:$B$7", formulas)
        self.assertNotIn("chart!$B$3:$B$32", formulas)
        self.assertIn('<c:ptCount val="5"/>', chart)
        self.assertIn("United States", chart)
        self.assertNotIn("absPath", workbook)
        self.assertIn('fullCalcOnLoad="1"', workbook)
        self.assertIn('<dimension ref="B1:AI9"/>', sheet)


class FiscalFigureTests(unittest.TestCase):
    def setUp(self):
        self.result = trends.main_fiscal_indicator_trend({"start_year": 2018, "end_year": 2031,
                                                          "first_projection_year": 2021},
                                                         FakeFetcher(weo_long()))
        self.figure = self.result.blocks[0][1].set_index("year")

    def test_layout_and_definitions(self):
        self.assertEqual(self.figure.index.max(), 2022)                        # cut to the data
        self.assertAlmostEqual(self.figure.loc[2018, "primary_balance_usa"], -6.0 + 4.0)
        self.assertAlmostEqual(self.figure.loc[2018, "debt_chn"], 80.0)
        # AE line excludes the United States: DEU and JPN, weights 10 / 10
        self.assertAlmostEqual(self.figure.loc[2018, "debt_ae_wavg"], 150.0)
        # band covers all AE members including the United States
        self.assertAlmostEqual(self.figure.loc[2018, "debt_ae_p25"], np.quantile([120, 60, 240], 0.25))
        # EM line excludes China: BRA (5) and IND (8)
        self.assertAlmostEqual(self.figure.loc[2018, "interest_em_wavg"], (6 * 5 + 5 * 8) / 13)
        # global line: every classified country, the WEO aggregate 001 is not a country
        weights = np.array([v[3] for v in DATA.values()])
        debt = np.array([v[0] for v in DATA.values()])
        self.assertAlmostEqual(self.figure.loc[2018, "debt_global"], (debt * weights).sum() / weights.sum())

    def test_workbook(self):
        with tempfile.TemporaryDirectory() as folder:
            path = excel_charts.write_fiscal_indicator_workbook(self.result.blocks[0][1], self.result.long,
                                                                Path(folder) / "fig.xlsx", notes=["n"])
            from openpyxl import load_workbook
            book = load_workbook(path)
            self.assertEqual(book.sheetnames, ["chart", "data", "detail", "notes"])
            self.assertEqual(len(book["chart"]._charts), 9)
            self.assertEqual(book["data"]["A2"].value, 2018)


class ToolTests(unittest.TestCase):
    def tearDown(self):
        tools._config.update({"weo_fetcher": None, "chart_output_dir": None})

    def test_research_tool_writes_workbook_and_dataset(self):
        with tempfile.TemporaryDirectory() as folder:
            tools.configure(weo_fetcher=FakeFetcher(weo_long()), chart_output_dir=folder)
            self.assertIn("run_global_debt_trend", tools.RESEARCH_TOOL_NAMES)
            state: dict = {}
            result = tools.research_tool_result("run_global_debt_trend", {"start_year": 2018, "indicator": None},
                                                state)
            self.assertTrue(result["ok"], result)
            self.assertTrue(Path(result["workbook"]).exists())
            self.assertTrue(Path(result["workbook"]).name.startswith("Public Debt to GDP ratio_"))
            self.assertEqual(result["retrieval_id"], "retrieval_1")
            self.assertIn("weight_coverage", state["frame"].columns)
            result = tools.research_tool_result("run_main_fiscal_indicator_trend", {}, state)
            self.assertTrue(result["ok"], result)
            self.assertEqual(result["retrieval_id"], "retrieval_2")

    def test_errors_are_returned_not_raised(self):
        tools.configure(weo_fetcher=lambda *args: pd.DataFrame())
        result = tools.research_tool_result("run_global_debt_trend", {}, {})
        self.assertFalse(result["ok"])
        self.assertIn("no data", result["error"])

    def test_cli_entry_point_signature(self):
        with tempfile.TemporaryDirectory() as folder:
            run = run_chart_update("global_debt_trend", {"start_year": 2018}, folder, FakeFetcher(weo_long()))
            self.assertTrue(any("WEO Live" in note for note in run["notes"]))


if __name__ == "__main__":
    unittest.main()
