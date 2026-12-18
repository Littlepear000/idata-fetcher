---
name: fp-chart-library-workflow
description: Routes every chart request through the team Chart Library - match the request against the library index, then reuse an exact match, run a variation with new parameters, or build a new chart type, hand over its code and ask whether to add it to the library. Use whenever the user asks for a chart or figure.
---

# FP chart library workflow

The team keeps tested charts in a **Chart Library**. This skill decides, for each chart request,
whether to reuse a library chart, adapt it, or build a new one, and when the library should grow.
Data, codes, weights and footnotes follow `fp-general-knowledge`.

## The library

- `chart_library/INDEX.md`: one line per chart type. Load only this file at the start.
- Each line points to the chart's full definition (its skill / method note, tool and template).
  Read the full definition **only** for the chart that matches.
- One entry per chart **type**. Variations (other countries, groups, indicator, years, weight) are
  parameters of that entry, never new entries.

## Workflow

### 1. Read the request

Note: chart type (bands, lines, bars, scatter...), indicator(s), countries or groups, years,
data source (WEO Live or a vintage), statistic (weighted average, median, percentiles...).

### 2. Match against the index

Compare the request with each index line. Then **show the user the best match and ask them to
confirm** in one short line, for example:

> This looks like **Global Debt Trend** with EM instead of Global. Use it?

If two entries fit, show both and let the user pick.

### 3. Classify and act

| Case | Test | Action |
|---|---|---|
| **Exact match** | Same chart as the library entry, default parameters | Run the library chart as defined |
| **Variation** | Same chart structure; only parameters change: country / group, indicator (series), years, weight, vintage | Run the library chart with the new parameters. Do **not** add anything to the library |
| **New chart type** | Different structure, statistics or data combination than every entry | Build it (step 4), then offer it to the library (step 5) |

When unsure between variation and new type, ask the user.

A variation must stay within the entry's allowed parameters (listed in its definition). If a change
needs new code, treat it as a new chart type.

### 4. Build a new chart type

- Retrieve data and compute with the rules in `fp-general-knowledge` (codes, groups, weights,
  coverage rule, source footnote).
- Write the chart as a reproducible script, not as numbers typed into the chat.
- Deliver the chart **and its code** to the user, with the data source, parameters and warnings.

### 5. Offer a new chart type to the library

After delivery, ask once:

> This is a new chart type (not in the library). Add it to the Chart Library for reuse?

- **Yes**: add one line to `chart_library/INDEX.md` and save the full definition (purpose,
  data and codes, method, allowed parameters, output, code location). Tell the user the entry may
  be refined later, once it is reused.
- **No**, or a one-off analysis: add nothing.
- Never ask for exact matches or variations.

## Rules

- Never change a library chart's definition or template while serving a request. If the user wants
  the entry itself changed, confirm first and describe the change.
- Keep the index short: one line per entry, under about 20 words.
- Every chart carries its source footnote (see `fp-general-knowledge`, Chart guidelines).
