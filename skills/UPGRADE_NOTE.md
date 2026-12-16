# Upgrade note: general knowledge and chart library workflow

Two new standalone skills. They add to the existing `fp_analysis_skills`; nothing in it needs to be
deleted.

| File | What it is |
|---|---|
| `fp-general-knowledge/SKILL.md` | Single source of truth for country metadata, WEO vintage vs Live, weighting, r - g / DSPB, chart guidelines |
| `fp-chart-library-workflow/SKILL.md` | How each chart request is matched to the library: exact match, variation, or new chart type |
| `fp-chart-library-workflow/chart_library/INDEX.md` | Library index, seeded with the two existing chart skills (+ Forecast Error, location to confirm) |

## What changed compared with what is applied now

1. **Non-fiscal weights now need confirmation.** Today `registry.default_weight` (`weight: "auto"`)
   applies `NGDPD` to non-fiscal indicators silently. New rule: the agent flags the indicator as
   non-fiscal and confirms with the user before using `NGDPD`. Suggested change: for non-`GG`
   codes, have `check_analysis_requirements` return a `questions_for_user` entry instead of
   choosing `NGDPD`.
2. **New: WEO vintage vs WEO Live** knowledge, and a vintage list to fill from the iData catalog.
3. **New: chart guidelines** from "General Formatting Guidelines for FM Charts": Arial, main palette,
   fixed colours per country group, axis and projection-area rules, source footnote.
4. **New: all team groups** in `fp-general-knowledge/data/country_groups.csv` (one row per
   country, a 0/1 column per group, 31 groups: regions, EMDE, G20, EA, EU, FCS, PRGT, ...) with
   labels in `group_labels.csv`. `knowledge/` loads only AE / EM / LIC today.
5. **New: chart library workflow.** `fp_analysis_skills/SKILL.md` says "If nothing fits, say so; do
   not improvise a calculation". For charts, the new workflow allows building a new chart type,
   with the code handed to the user. Suggested: keep that rule for analysis skills, and add a line
   pointing chart requests to `fp-chart-library-workflow`.

## Suggested wiring

- Load `fp-general-knowledge` in both the Research and Analysis assistants.
- In `fp_analysis_skills/SKILL.md`, replace the "Background knowledge you can rely on" section
  with one line: "See fp-general-knowledge." This avoids two copies drifting apart.
- Unchanged: country tables in `knowledge/`, method notes in `references/`, all code and tests
  except item 1.
