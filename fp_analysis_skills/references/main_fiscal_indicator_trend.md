# Main Fiscal Indicator Trend (`main_fiscal_indicator_trend`)

Regular-update chart: Fiscal Monitor Figure 1.4 ("Fiscal indicators distribution bands", 1 x 3 panels
by variable, each split by income group), rebuilt straight from WEO Live.

Origin: the FM conjunctural replication package (`2025-09_FM-conjunctural-replication`):
`pyScripts/2025-12_FM-Apr26/plotPrimaryBalanceBands.py`, with its inputs from `retrieveWEOData.py`
(WEO Live query) and `calculateDebtStabBalance.py` (global aggregate, primary balance). Instead of the
saved `WEO.dta` / `WEO_enhanced.dta`, every run queries WEO Live.

## Data

`get_idata_data("IMF.RES.WEO:WEO_LIVE", key=".GGXWDG_GDP+GGEI_GDP+GGXCNL_GDP+NGDP_FY_USD.A",
longformat=True)`, all countries, annual (the codes used by the FM `retrieveWEOData.py`).

| Panel | Variable | Definition |
|---|---|---|
| 1 | Government debt | `GGXWDG_GDP` |
| 2 | Interest payments | `GGEI_GDP` |
| 3 | Primary balance | `GGXCNL_GDP + GGEI_GDP` (overall balance plus interest), as in the FM script |

## Series per panel

For each variable and each income group (team classification: AE, EM, LIC):

| Series | Countries | Statistic |
|---|---|---|
| Interquartile band | all group members | p25 and p75 (unweighted) |
| Group line | AE excl. United States; EM excl. China; LIC | weighted average |
| Country line | United States (AE panel), China (EM panel) | the country's value |
| Global line | all classified countries (Global) | weighted average |

Weights: `NGDP_FY_USD` for every weighted average, with the 80% coverage rule (left empty when the
countries with data hold less than 80% of the group's weight that year). Years 2015-2031 by default.

## Differences from the FM script (on purpose)

- Groups are the team classification (AE 43 / EM 96 / LIC 58 from the country dummy file) instead of
  the FM `countryTable.csv` (`devClass`: 42 / 96 / 58).
- The FM script weights the group lines by `NGDPD` and the global line by `NGDP_FY_USD`; here all
  lines use `NGDP_FY_USD` (team rule for fiscal variables). Pass `weight: "NGDPD"` to reproduce the
  FM group lines more closely.
- The global primary balance is the weighted average of the country primary balances; the FM script
  adds the separately weighted overall balance and interest. The difference comes only from countries
  with one of the two series missing.
- The coverage rule is new; the FM script returned 0 when no weight was available.

## Output

`Main Fiscal Indicator Trend_<yyyymmdd>.xlsx`, default folder `~/Downloads`:

- `chart`: nine native Excel charts (rows: debt, interest, primary balance; columns: AE, EM, LIC),
  each a shaded p25-p75 band with the group, country and global lines.
- `data`: the plotted series (year, then p25, IQR, weighted average, country and global per panel).
- `detail`: long table (variable, group, statistic, year, value, n_countries, weight_coverage).
- `notes`: source, retrieval time, weight rule, definitions, first projection year, warnings.

The FM CSV layout (`debt_global`, `debt_ae_p25`, `debt_ae_p75`, `debt_ae_wavg`, `debt_usa`, ...) is
the dataset saved in the web app.

## Parameters

| Parameter | Default | Notes |
|---|---|---|
| `weight` | `NGDP_FY_USD` | `NGDPD` reproduces the FM group lines; `none` for simple means |
| `start_year` / `end_year` | 2015 / 2031 | end is cut to the last year in WEO Live |
| `min_weight_coverage` | 80 | percent |
| `first_projection_year` | current year | written in the notes (FM shades the projection years) |
