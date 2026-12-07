"""Rebuild a regular-update chart from WEO Live without the web app.

Needs imf_datatools with an authorized iData session. Examples, from the fp_analysis_skills folder:

    python scripts/run_chart_update.py global_debt_trend
    python scripts/run_chart_update.py global_debt_trend --indicator GGXONLB_GDP --groups Global AE EM LIC
    python scripts/run_chart_update.py main_fiscal_indicator_trend --start-year 2015 --end-year 2031
    python scripts/run_chart_update.py global_debt_trend --output-dir "C:/Users/me/Charts"
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fp_analysis.chart_updates import CHART_SKILLS, run_chart_update  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("skill", choices=CHART_SKILLS)
    parser.add_argument("--indicator", help="global_debt_trend: WEO Live code (default GGXWDG_GDP)")
    parser.add_argument("--groups", nargs="+", help="global_debt_trend: e.g. Global USA CHN 'EM excl. CHN'")
    parser.add_argument("--weight", help="weight code (default NGDP_FY_USD) or none")
    parser.add_argument("--start-year", type=int)
    parser.add_argument("--end-year", type=int)
    parser.add_argument("--min-weight-coverage", type=float, help="percent, default 80")
    parser.add_argument("--first-projection-year", type=int, help="main_fiscal_indicator_trend only")
    parser.add_argument("--output-dir", help="default: ~/Downloads")
    args = parser.parse_args()
    params = {"indicator": args.indicator, "groups": args.groups, "weight": args.weight,
              "start_year": args.start_year, "end_year": args.end_year,
              "min_weight_coverage": args.min_weight_coverage,
              "first_projection_year": args.first_projection_year}
    if args.skill == "global_debt_trend":
        params.pop("first_projection_year")
    else:
        params.pop("indicator")
        params.pop("groups")
    result = run_chart_update(args.skill, {k: v for k, v in params.items() if v is not None}, args.output_dir)
    print(f"Saved {result['path']}")
    for note in result["notes"]:
        print(f"- {note}")


if __name__ == "__main__":
    main()
