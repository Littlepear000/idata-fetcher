"""Regular-update chart skills: Global Debt Trend and Main Fiscal Indicator Trend.

Both pull their inputs straight from WEO Live (weo_live.fetch_panel), compute group statistics with
the team's rules and hand the result to excel_charts for the workbook.

* global_debt_trend: the team chart "Public debt to GDP ratio" (fadfp_useful_charts/Public debt-to-GDP/
  public_debt_to_gdp.py, ImfFrame.export_agg_detail) made generic: any WEO Live ratio, any groups.
  Per group and year: mean, weighted_avg, median, p25, p75, p10, p90, interquartile, 10-90th.
* main_fiscal_indicator_trend: Fiscal Monitor Figure 1.4 (FM conjunctural package,
  plotPrimaryBalanceBands.py): debt, interest and primary balance (% of GDP); per AE / EM / LIC the
  interquartile band, the weighted average (AE excl. USA, EM excl. China), the United States and China,
  and the global weighted average.

Team rules applied to every weighted average:
* weight = fiscal-year nominal GDP in US dollars (NGDP_FY_USD) unless the caller chooses another;
* a weighted average is shown only when the countries with a value hold at least ``min_coverage``
  percent (default 80) of the group's total weight in that year; otherwise it is left empty.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Iterable, Sequence

import numpy as np
import pandas as pd

from . import aggregate, countries
from .weo_live import Fetcher, fetch_panel

FISCAL_WEIGHT = "NGDP_FY_USD"
MIN_COVERAGE = 80.0
STAT_COLUMNS = ["year", "mean", "weighted_avg", "median", "p25", "p75", "p10", "p90", "interquartile", "10-90th"]

_EXCL = re.compile(r"^(?P<base>.+?)\s+(?:excl\.?|excluding|ex\.?|without)\s+(?P<rest>.+)$", re.IGNORECASE)


class TrendError(ValueError):
    """The request cannot be computed as asked."""


@dataclass
class Group:
    label: str
    members: list[str]                       # ISO3 codes as in WEO Live
    spec: str
    excluded: list[str] = field(default_factory=list)


def _country(text: str) -> dict[str, Any]:
    record = countries.lookup(text)
    if record is None or not isinstance(record.get("iso3"), str):
        raise TrendError(f"'{text}' is not a country or group in the team country table. Use Global, AE, EM, "
                         "LIC, an ISO3 code or a country name, optionally with 'excl. <countries>'.")
    return record


def resolve_group(spec: str) -> Group:
    """'Global' | 'AE' / 'EM' / 'LIC' (or their names) | a country | '<group> excl. <c1>, <c2>'."""
    text = str(spec).strip()
    excluded: list[str] = []
    match = _EXCL.match(text)
    if match:
        text = match.group("base").strip()
        for part in re.split(r",|\band\b|\+", match.group("rest")):
            if part.strip():
                excluded.append(_country(part.strip())["iso3"])
    table = countries.tables()["countries"]
    classified = table[table["income_group"].notna() & table["iso3"].notna()]
    if text.casefold() in {"global", "world", "all countries"}:
        label, members = countries.GLOBAL_LABEL, classified["iso3"].tolist()
    elif countries.income_code(text):
        code = countries.income_code(text)
        label, members = code, classified[classified["income_group"] == code]["iso3"].tolist()
    else:
        if excluded:
            raise TrendError(f"'excl.' only applies to a group, not to the country '{text}'.")
        record = _country(text)
        return Group(record["country"], [record["iso3"]], spec)
    members = [code for code in members if code not in excluded]
    if excluded:
        names = ", ".join(_country(code)["country"] for code in excluded)
        label = f"{label} excl. {names}"
    return Group(label, sorted(members), spec, excluded)


def _year_frame(start_year: int | None, end_year: int | None, panel: pd.DataFrame) -> pd.DataFrame:
    first = int(start_year) if start_year is not None else int(panel["year"].min())
    last = int(end_year) if end_year is not None else int(panel["year"].max())
    return pd.DataFrame({"year": list(range(first, last + 1))})


def group_trend(panel: pd.DataFrame, indicator: str, group: Group, weight: str | None,
                min_coverage: float = MIN_COVERAGE, start_year: int | None = None,
                end_year: int | None = None) -> pd.DataFrame:
    """Statistics of one group, one row per year (years without data stay as empty rows).

    Columns: STAT_COLUMNS + n_countries, weight_coverage (%), weighted_avg_note.
    Same statistics as ImfFrame.export_agg_detail; the weighted average is blanked below the
    coverage threshold.
    """
    stats = aggregate.group_statistics(panel, indicator, {group.label: group.members}, weight or None,
                                       start_year, end_year)
    stats = stats.rename(columns={"weighted_mean": "weighted_avg", "iqr": "interquartile", "p10_p90": "10-90th"})
    stats["weighted_avg_note"] = ""
    if weight:
        low = stats["weighted_avg"].notna() & (stats["weight_coverage"].fillna(0) < float(min_coverage))
        stats.loc[low, "weighted_avg_note"] = stats.loc[low, "weight_coverage"].map(
            lambda share: f"left empty: weight coverage {share:.0f}% < {min_coverage:g}%")
        stats.loc[low, "weighted_avg"] = np.nan
    years = _year_frame(start_year, end_year, panel)
    out = years.merge(stats.drop(columns=["group"]), on="year", how="left")
    out["n_countries"] = out["n_countries"].fillna(0).astype(int)
    out["weighted_avg_note"] = out["weighted_avg_note"].fillna("")
    return out[STAT_COLUMNS + ["n_countries", "weight_coverage", "weighted_avg_note"]]


def _missing_members(panel: pd.DataFrame, group: Group, indicator: str) -> list[str]:
    present = set(panel.loc[panel[indicator].notna(), "country"].astype(str))
    return sorted(set(group.members) - present)


# --------------------------------------------------------------------------------------------
# Global Debt Trend
# --------------------------------------------------------------------------------------------
GLOBAL_DEBT_TREND_DEFAULTS = {
    "indicator": "GGXWDG_GDP",          # general government gross debt, % of GDP (WEO Live code)
    "weight": FISCAL_WEIGHT,
    "groups": ["Global", "USA", "CHN"],
    "start_year": 2000,
    "end_year": None,                    # last year with data
    "min_weight_coverage": MIN_COVERAGE,
}


@dataclass
class TrendResult:
    blocks: list[tuple[str, pd.DataFrame]]   # (label, frame) in chart order
    long: pd.DataFrame                       # every block stacked, with a 'group' column
    params: dict[str, Any]
    warnings: list[str]
    lineage: dict[str, Any]


def global_debt_trend(params: dict[str, Any] | None = None, fetcher: Fetcher | None = None,
                      panel: pd.DataFrame | None = None) -> TrendResult:
    """Fetch the indicator and weight from WEO Live and compute one statistics block per group.

    ``panel`` (country, year, codes) may be given instead of fetching, e.g. in tests.
    """
    params = {**GLOBAL_DEBT_TREND_DEFAULTS, **{k: v for k, v in (params or {}).items() if v is not None}}
    indicator = str(params["indicator"]).strip().upper()
    weight = str(params["weight"]).strip().upper()
    weight = "" if weight in {"", "NONE"} else weight
    groups = [resolve_group(spec) for spec in params["groups"]]
    if not groups:
        raise TrendError("At least one group is needed.")
    lineage: dict[str, Any] = {"source": "panel given by caller"}
    if panel is None:
        panel, lineage = fetch_panel([indicator] + ([weight] if weight else []), params["start_year"],
                                     params["end_year"], fetcher)
    for code in [indicator] + ([weight] if weight else []):
        if code not in panel.columns:
            raise TrendError(f"{code} is not in the data.")
    if params["end_year"] is None:
        params["end_year"] = int(panel.loc[panel[indicator].notna(), "year"].max())
    warnings: list[str] = []
    blocks = []
    for group in groups:
        frame = group_trend(panel, indicator, group, weight, float(params["min_weight_coverage"]),
                            params["start_year"], params["end_year"])
        blocks.append((group.label, frame))
        missing = _missing_members(panel, group, indicator)
        if missing and len(group.members) > 1:
            warnings.append(f"{group.label}: {len(missing)} of {len(group.members)} countries have no {indicator} "
                            f"in any year, e.g. {missing[:8]}.")
        blanked = frame[frame["weighted_avg_note"] != ""]["year"].tolist()
        if blanked:
            warnings.append(f"{group.label}: weighted average left empty in {blanked} "
                            f"(weight coverage below {params['min_weight_coverage']:g}%).")
    long = pd.concat([frame.assign(group=label) for label, frame in blocks], ignore_index=True)
    long = long[["group"] + [c for c in long.columns if c != "group"]]
    params = {**params, "indicator": indicator, "weight": weight or "none",
              "group_labels": [label for label, _ in blocks]}
    return TrendResult(blocks, long, params, warnings, lineage)


# --------------------------------------------------------------------------------------------
# Main Fiscal Indicator Trend (Fiscal Monitor Figure 1.4)
# --------------------------------------------------------------------------------------------
FISCAL_VARIABLES = [   # (label used in column names, panel title, how it is built)
    ("debt", "Government debt", "GGXWDG_GDP"),
    ("interest", "Interest payments", "GGEI_GDP"),
    ("primary_balance", "Primary balance", "GGXCNL_GDP + GGEI_GDP"),
]
MAIN_FISCAL_CODES = ["GGXWDG_GDP", "GGEI_GDP", "GGXCNL_GDP"]
MAIN_FISCAL_DEFAULTS = {
    "weight": FISCAL_WEIGHT,
    "start_year": 2015,
    "end_year": 2031,
    "min_weight_coverage": MIN_COVERAGE,
    "first_projection_year": None,     # default: current calendar year
}
# (key, band group, weighted-average line group, country line)
FIGURE_GROUPS = [
    ("ae", "AE", "AE excl. USA", "USA"),
    ("em", "EM", "EM excl. CHN", "CHN"),
    ("lic", "LIC", "LIC", None),
]


def add_primary_balance(panel: pd.DataFrame) -> pd.DataFrame:
    """Primary balance = overall balance (GGXCNL_GDP) + interest (GGEI_GDP), % of GDP, as in the FM script."""
    panel = panel.copy()
    panel["PRIMARY_BALANCE"] = panel["GGXCNL_GDP"] + panel["GGEI_GDP"]
    return panel


def main_fiscal_indicator_trend(params: dict[str, Any] | None = None, fetcher: Fetcher | None = None,
                                panel: pd.DataFrame | None = None) -> TrendResult:
    """Series of FM Figure 1.4 from WEO Live.

    ``blocks`` holds one wide table (label 'figure') with columns ``<var>_global``,
    ``<var>_<grp>_p25`` / ``_p75`` / ``_wavg``, ``<var>_usa`` and ``<var>_chn`` (the FM CSV layout);
    ``long`` holds every statistic with weight coverage.
    """
    params = {**MAIN_FISCAL_DEFAULTS, **{k: v for k, v in (params or {}).items() if v is not None}}
    weight = str(params["weight"]).strip().upper()
    weight = "" if weight in {"", "NONE"} else weight
    if params["first_projection_year"] is None:
        params["first_projection_year"] = pd.Timestamp.now().year
    lineage: dict[str, Any] = {"source": "panel given by caller"}
    if panel is None:
        panel, lineage = fetch_panel(MAIN_FISCAL_CODES + ([weight] if weight else []), params["start_year"],
                                     params["end_year"], fetcher)
    panel = add_primary_balance(panel)
    columns = {"debt": "GGXWDG_GDP", "interest": "GGEI_GDP", "primary_balance": "PRIMARY_BALANCE"}
    start, end = int(params["start_year"]), int(params["end_year"])
    end = min(end, int(panel["year"].max()))
    params["end_year"] = end
    minimum = float(params["min_weight_coverage"])
    wide = pd.DataFrame({"year": list(range(start, end + 1))})
    long_parts, warnings = [], []
    global_group = resolve_group("Global")

    def add(name: str, frame: pd.DataFrame, column: str, var: str, group_label: str, statistic: str):
        wide[name] = wide[["year"]].merge(frame[["year", column]], on="year", how="left")[column]
        part = frame[["year", column, "n_countries", "weight_coverage"]].rename(columns={column: "value"})
        long_parts.append(part.assign(variable=var, group=group_label, statistic=statistic))

    for var, _title, _how in FISCAL_VARIABLES:
        code = columns[var]
        stats = group_trend(panel, code, global_group, weight, minimum, start, end)
        add(f"{var}_global", stats, "weighted_avg", var, "Global", "weighted_avg")
        for key, band_spec, line_spec, country in FIGURE_GROUPS:
            band = group_trend(panel, code, resolve_group(band_spec), weight, minimum, start, end)
            add(f"{var}_{key}_p25", band, "p25", var, band_spec, "p25")
            add(f"{var}_{key}_p75", band, "p75", var, band_spec, "p75")
            line_group = resolve_group(line_spec)
            line = group_trend(panel, code, line_group, weight, minimum, start, end)
            add(f"{var}_{key}_wavg", line, "weighted_avg", var, line_group.label, "weighted_avg")
            for frame, label in ((stats, "Global"), (line, line_group.label)):
                blanked = frame[frame["weighted_avg_note"] != ""]["year"].tolist()
                if blanked and not any(label in w and var in w for w in warnings):
                    warnings.append(f"{var}, {label}: weighted average left empty in {blanked} "
                                    f"(weight coverage below {minimum:g}%).")
            if country:
                single = group_trend(panel, code, resolve_group(country), None, minimum, start, end)
                add(f"{var}_{country.lower()}", single, "mean", var, country, "value")
    long = pd.concat(long_parts, ignore_index=True)[
        ["variable", "group", "statistic", "year", "value", "n_countries", "weight_coverage"]]
    params = {**params, "weight": weight or "none"}
    return TrendResult([("figure", wide)], long, params, warnings, lineage)
