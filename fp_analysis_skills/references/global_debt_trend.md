# Global Debt Trend (`global_debt_trend`)

Regular-update chart. Rebuilds the team chart "Public debt to GDP ratio" straight from WEO Live, and
works the same way for any other WEO Live ratio.

Origin: `fadfp_useful_charts/Public debt-to-GDP/public_debt_to_gdp.py` (fadfpdata
`ImfFrame.export_agg_detail`) and the Excel template `Public Debt to GDP ratio_20251016.xlsx`
(shipped as `templates/global_debt_trend_template.xlsx`). The team classes `EcosData`, `Dummy` and
`pandaspro` are replaced by a direct WEO Live query and the team country table in `knowledge/`.

## Data

| Code | Meaning | Role |
|---|---|---|
| `GGXWDG_GDP` (default) | General government gross debt, % of GDP | indicator (team name `ggxwdg_gdp`) |
| `NGDP_FY_USD` (default) | Nominal GDP, fiscal year, US dollars | weight (team name `ngdp_fy_usd`) |

One query, all countries: `get_idata_data("IMF.RES.WEO:WEO_LIVE", key=".GGXWDG_GDP+NGDP_FY_USD.A",
longformat=True)` with `idata_utilities.PRIVATE = True`. The empty first segment returns every area;
WEO aggregates are not used. Annual frequency only.

## Groups

Default blocks, in chart order: `Global`, `USA`, `CHN` (labels Global, United States, China).

- `Global` = every country with an AE / EM / LIC flag in the team dummy file (197 countries; the
  `Dummy().noagg` list of the original script).
- `AE` / `EM` / `LIC` = team income groups; an ISO3 code or country name = one country;
  `<group> excl. <ISO3>[, <ISO3>]` removes countries (e.g. `EM excl. CHN`).

## Statistics (per group and year)

`mean`, `weighted_avg`, `median`, `p25`, `p75`, `p10`, `p90`, `interquartile` (p75 - p25),
`10-90th` (p90 - p10), over the countries with a value that year (pandas linear quantiles, as in
`export_agg_detail`).

```
weighted_avg = sum(x_i * w_i) / sum(w_i)   over countries with both x and w
coverage     = sum(w_i of countries with x) / sum(w_i of all group members with w)
```

Coverage rule (team decision, 2026-12-07): the weighted average is shown only when coverage is at
least 80% (`min_weight_coverage`). Otherwise the cell is left empty and a warning names the years.
This replaces the manual blanking of Global 2000 in the original script: with WEO Live data the
2000 coverage is about 69%, so that year is left empty by the rule.

## Output

A copy of the template, `Public Debt to GDP ratio_<yyyymmdd>.xlsx` (other indicators:
`Global Debt Trend <CODE>_<yyyymmdd>.xlsx`), default folder `~/Downloads`:

- Sheet `chart`: one block per group, as `export_agg_detail` writes it (label in row 1, header in
  row 2, years below; blocks start at B, N, Z, ...), then source, weight rule and warnings two rows
  under the data.
- The chart is unchanged in design: floating bar = p25 (invisible) + interquartile range of Global;
  lines = Global weighted average, Global median, United States, China (first three blocks). Its
  ranges are moved to the last year written, so new WEO years appear without editing the chart.
- In the web app, the long table (group, year, statistics, n_countries, weight_coverage) is also
  saved as a dataset.

## Parameters

| Parameter | Default | Notes |
|---|---|---|
| `indicator` | `GGXWDG_GDP` | any WEO Live ratio / rate / per-capita code; never a level in national currency |
| `weight` | `NGDP_FY_USD` | another code, or `none` for simple means |
| `groups` | `["Global", "USA", "CHN"]` | the template chart plots the first three blocks |
| `start_year` / `end_year` | 2000 / last year with data | years after the latest actual are projections |
| `min_weight_coverage` | 80 | percent |

## Limits

- The template's chart titles and legend say "Global", "United States", "China": with other groups
  the numbers are correct but the legend text should be edited, or a template made for them.
- The original script also computed "World excluding US and China" without exporting it; pass
  `groups: ["Global excl. USA, CHN"]` to get it.
