"""Run a regular-update chart skill end to end: WEO Live -> statistics -> Excel workbook.

Used by the Research-stage tools (tools.py) and by scripts/run_chart_update.py.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from . import excel_charts, trends
from .weo_live import WEO_LIVE, Fetcher

CHART_SKILLS = ("global_debt_trend", "main_fiscal_indicator_trend")


def _notes(result: trends.TrendResult, retrieved: str, extra: list[str]) -> list[str]:
    params = result.params
    weight = params["weight"]
    rule = (f"Weighted averages use {weight}; a weighted average is shown only when countries with data "
            f"hold at least {params['min_weight_coverage']:g}% of the group's {weight} in that year."
            if weight != "none" else "Simple (unweighted) averages; no weight.")
    return [f"Source: IMF WEO Live ({WEO_LIVE}), retrieved {retrieved}.", rule,
            "Country groups: team classification (country dummy file; Global = AE + EM + LIC).", *extra]


def run_chart_update(skill_id: str, params: dict[str, Any] | None = None, output_dir: str | Path | None = None,
                     fetcher: Fetcher | None = None, file_name: str | None = None) -> dict[str, Any]:
    """Fetch, compute and write the workbook. Returns a summary with ``path``, ``frame`` (long table),
    ``params``, ``warnings`` and ``lineage``."""
    output_dir = Path(output_dir) if output_dir else Path.home() / "Downloads"
    stamp = date.today().strftime("%Y%m%d")
    if skill_id == "global_debt_trend":
        result = trends.global_debt_trend(params, fetcher)
        indicator = result.params["indicator"]
        name = file_name or ("Public Debt to GDP ratio" if indicator == "GGXWDG_GDP" else f"Global Debt Trend {indicator}")
        retrieved = result.lineage.get("retrieved_at", stamp)
        notes = _notes(result, retrieved, [
            f"Indicator: {indicator}. Statistics per group and year as in ImfFrame.export_agg_detail "
            "(mean, weighted_avg, median, p25, p75, p10, p90, interquartile, 10-90th).",
            *[f"Warning: {warning}" for warning in result.warnings]])
        path = excel_charts.fill_block_template(result.blocks, output_dir / f"{name}_{stamp}.xlsx", notes=notes)
    elif skill_id == "main_fiscal_indicator_trend":
        result = trends.main_fiscal_indicator_trend(params, fetcher)
        name = file_name or "Main Fiscal Indicator Trend"
        retrieved = result.lineage.get("retrieved_at", stamp)
        notes = _notes(result, retrieved, [
            "Fiscal Monitor Figure 1.4 layout: per income group the interquartile range (p25-p75, all members), "
            "the weighted average (AE excl. United States, EM excl. China, LIC), the United States and China, "
            "and the global weighted average (all classified countries).",
            "Debt = GGXWDG_GDP; interest = GGEI_GDP; primary balance = GGXCNL_GDP + GGEI_GDP (% of GDP).",
            f"Years from {result.params['first_projection_year']} are WEO projections.",
            *[f"Warning: {warning}" for warning in result.warnings]])
        path = excel_charts.write_fiscal_indicator_workbook(result.blocks[0][1], result.long,
                                                            output_dir / f"{name}_{stamp}.xlsx", notes=notes)
    else:
        raise ValueError(f"Unknown chart skill {skill_id!r}. Known: {list(CHART_SKILLS)}.")
    return {"skill_id": skill_id, "path": str(path), "frame": result.long, "params": result.params,
            "warnings": result.warnings, "lineage": result.lineage, "notes": notes}
