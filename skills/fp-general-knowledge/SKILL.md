---
name: fp-general-knowledge
description: Background knowledge every FP data task relies on - country metadata (names, IFS/ISO codes, country groups), WEO data context (vintages vs WEO Live), weighting rules for group averages, standard fiscal concepts (r - g, debt-stabilizing primary balance) and chart guidelines. Read it before any data retrieval, analysis or chart task that involves countries, WEO data, group averages or these concepts.
---

# FP general knowledge

Shared prior knowledge for the retrieval, analysis and chart skills. It is the single place where
these facts are defined: other skills point here instead of repeating them. When this file and
another skill disagree, follow this file and tell the user about the conflict.

Five sections:

1. Metadata: countries, codes, country groups
2. Data context: WEO vintages and WEO Live
3. Weighting: which weight a group average uses
4. Concepts and calculations
5. Chart guidelines

---

## 1. Metadata

### Country names and codes

| Code | Used by | Example |
|---|---|---|
| ISO3 | WEO Live and most iData databases | `AFG` |
| IFS code (numeric IMF code) | team files (`ifscode`) | `512` |
| Name variants | spreadsheets, user requests | "Afghanistan, I.S. of", "Afghanistan" |

- Tables: `fp_analysis_skills/knowledge/countries.csv` (one row per country: ifscode, iso3, iso2,
  country, income group) and `country_aliases.csv` (name variant -> ifscode, iso3).
- Match a user's country by any of the three. If an identifier is not in the tables, ask the user;
  never guess.
- Kosovo is `KOS` in the team tables; other datasets may use `UVK` or `XKX`.
- WEO aggregate codes (`weo_aggregates.csv`, e.g. World, G110) are groups, never countries.

### Country groups

Default: the **team income classification** from the country dummy file (2026-01-15).

| Group | Label | Countries |
|---|---|---|
| AE | Advanced Economies | 43 |
| EM | Emerging Markets | 96 |
| LIC | Low-Income Developing Countries | 58 |
| Global | all classified countries (AE + EM + LIC) | 197 |

- Alternative: the **official WEO groups** (AE / EMMIE / LIDC). Membership differs slightly. Use them
  only when the user asks, and always state which classification was used.
- Today's classification is applied to all years (no historical reclassification).
- Exclusions are written `<group> excl. <ISO3>`, e.g. `EM excl. CHN`.
- Not classified: Anguilla, Montserrat, Korea DPR, Serbia and Montenegro. Report them when left out.

### Other team groups

`data/country_groups.csv` has one row per country (ifscode, iso3, name, income group, IMF region)
and a 0/1 column for each of the 31 team groups in the dummy file: AE, EM, LIC, EMDE, IMF regions,
PRGT, FCS, G7, G20 (all / advanced / emerging), euro area, EU, oil exporters, LAC, SSA, MENA,
emerging / low-income Asia, advanced / emerging Europe, AE excl. US, EM excl. China, EMDE excl.
China. `data/group_labels.csv` gives each column's label and size. Labels marked "to confirm" need
checking before they appear on a chart. Rebuild with `data/build_country_groups.py` when the dummy
file changes.

---

## 2. Data context: WEO vintage vs WEO Live

| Term | What it is | iData database |
|---|---|---|
| **WEO Live** | The working WEO database, updated continuously. Default for every request. | `IMF.RES.WEO:WEO_LIVE` |
| **WEO vintage** | A frozen copy of WEO as published in one release (e.g. April 2025, October 2025). Never changes. | one database id per release, archived in iData |

Rules:

- Default to WEO Live. Use a vintage only when the user names one or approves it.
- Never treat a vintage as current, and never substitute one for WEO Live when WEO Live fails.
- "Latest data" means WEO Live. "Published WEO" or "the April WEO" means a vintage: confirm which.
- Vintage ids: read them from the iData catalog (search with archived vintages included) and show
  the user the matching ids to confirm. Do not recall ids from memory.
- Charts that compare vintages (e.g. **Forecast Error**: the forecast made in one vintage against
  the outturn in a later vintage or WEO Live) must label each series with its vintage.

### Vintage list

| Release | iData database id |
|---|---|
| _to be filled from the iData catalog_ | |

---

## 3. Weighting rules for group averages

| Indicator type | Default weight | Agent action |
|---|---|---|
| **Fiscal** (codes starting `GG`, and r - g, DSPB, primary balance gaps) | `NGDP_FY_USD`: nominal GDP, fiscal year, US dollars | Apply by default; state it in the output |
| **Non-fiscal** (e.g. real GDP growth, inflation, current account) | `NGDPD`: GDP, current prices, US dollars | **Flag** the indicator as non-fiscal and **confirm with the user** before weighting by `NGDPD` |

- Our work is fiscal research, so `NGDP_FY_USD` is the default. Do not switch weights silently.
- If the needed weight is missing from the data, ask: fetch it, use another weight, or simple means.
- Weighted mean = sum(x_i * w_i) / sum(w_i), over countries with both values, same-year weights.
- Coverage rule for chart series: show a weighted average only when countries with data hold at
  least 80% of the group's weight that year; otherwise leave it empty and name the years.
- Average only ratios, rates or per-capita figures across countries, never national-currency levels.

---

## 4. Concepts and calculations

All annual. Fetch from one year before the first output year (lagged terms).

### r - g (interest-growth differential)

```
g_t     = NGDP_t / NGDP_t-1 - 1            nominal GDP growth, national currency
r_t     = GGEI_t / GGXWDG_t-1              effective interest rate on last year's debt
r - g   = r_t - g_t                        plain differential (team chart default)
(r-g)/(1+g)                                growth-adjusted, the term on d_t-1 in debt dynamics
```

- r is the **effective** rate (interest paid / debt stock), not a market or bond yield. Use market
  yields only if the user explicitly asks, and say it is a different measure.
- Fetch `GGEI`, `GGXWDG`, `NGDP` in one request so they share currency and scale.

### Debt-stabilizing primary balance (DSPB)

```
dspb_t   = d_t-1 * (r_t - g_t) / (1 + g_t)     d = GGXWDG_NGDP, gross debt % of GDP
pb_gap_t = pb_t - dspb_t                       pb = GGXONLB_NGDP, primary balance % of GDP
```

- pb_gap < 0: the primary balance is below the stabilizing level, so debt-to-GDP rises.
- Ignores stock-flow adjustments and FX valuation (standard simplified identity).
- Team presentation rule: gaps at or below -10 pp are excluded as outliers; always report how many.

Detailed method notes: `fp_analysis_skills/references/r_minus_g.md` and `dspb.md`.

---

## 5. Chart guidelines

Source: team document "General Formatting Guidelines for FM Charts".

### Font

Arial, black.

### Main colours (in this order for generic series)

| Colour | RGB | Hex |
|---|---|---|
| Blue | 0 93 166 | `#005DA6` |
| Yellow | 243 188 72 | `#F3BC48` |
| Red | 170 31 46 | `#AA1F2E` |
| Green | 73 118 55 | `#497637` |
| Purple | 106 74 133 | `#6A4A85` |

### Country group colours (always use these for these groups)

| Series | Colour | RGB | Hex |
|---|---|---|---|
| Global | black | 0 0 0 | `#000000` |
| AE | blue | 0 93 166 | `#005DA6` |
| EM | green | 73 118 55 | `#497637` |
| LIDC / LIC | purple | 112 48 160 | `#7030A0` |
| EMDE | lighter green | 0 176 80 | `#00B050` |
| United States | red | 255 0 0 | `#FF0000` |
| China | yellow | 255 192 0 | `#FFC000` |
| Average lines | black | 0 0 0 | `#000000` |

Note: the LIDC purple differs from the main-palette purple; use the group colour for LIDC.

### Axes and projections

- x-axis: black. y-axis line: not shown.
- Projection years: a grey rectangle over the projection period (RGB 127 127 127, `#7F7F7F`,
  85% transparency), with the text "Projection" centred at its top or bottom.
- Projection bars (bar charts): RGB 142 180 227, `#8EB4E3`.

### Source footnote

Every chart has one. Name the database and, for WEO, Live or the vintage, plus the retrieval date.
Example: "Source: IMF, World Economic Outlook (WEO Live), retrieved 16 Dec 2026; IMF staff
calculations." Add the weight rule and country group classification when the chart shows group
averages. Exact wording can differ by chart.
