"""Build country_groups.csv and group_labels.csv from the team dummy file.

Usage: python build_country_groups.py Dummy_YYYYMMDD.xlsx <output folder>
country_groups.csv: one row per country (aggregate rows dropped), ifscode / iso3 / name,
income and region, then one 0/1 column per group in the dummy file.
group_labels.csv: group column -> label and number of member countries.
"""
import sys
from pathlib import Path
import pandas as pd

LABELS = {
    "ae": "Advanced Economies", "em": "Emerging Markets", "lic": "Low-Income Developing Countries",
    "emde": "Emerging Market and Developing Economies (EM + LIC)", "oil_exporter": "Oil exporters",
    "region_afr": "IMF region: Africa", "region_apd": "IMF region: Asia and Pacific", "region_eur": "IMF region: Europe",
    "region_mcd": "IMF region: Middle East and Central Asia", "region_whd": "IMF region: Western Hemisphere",
    "prgt": "PRGT-eligible", "fcs": "Fragile and conflict-affected states",
    "fcs_24": "Fragile and conflict-affected states, 2024 list (to confirm)",
    "fcs_25": "Fragile and conflict-affected states, 2025 list (to confirm)",
    "noagg": "All countries (no aggregates)", "g7": "G7", "g20": "G20", "g20_adv": "G20 advanced", "g20_em": "G20 emerging",
    "ea": "Euro area", "eu": "European Union", "ae_noUS": "AE excl. United States", "em_nochina": "EM excl. China",
    "adv_eur": "Advanced Europe", "em_eur": "Emerging Europe", "emde_nochina": "EMDE excl. China",
    "lac": "Latin America and the Caribbean", "em_asia": "Emerging Asia", "lic_asia": "Low-income Asia",
    "ssa": "Sub-Saharan Africa", "mena": "Middle East and North Africa",
}
ID = ["ifscode", "isocode", "country", "income", "region"]
SKIP = {"all"}                                    # 'all' also flags aggregate rows

src, out = sys.argv[1], Path(sys.argv[2])
d = pd.read_excel(src)
d = d[d["income"].notna() | d["isocode"].notna()]  # drop WEO aggregate rows (no ISO3, no income group)
groups = [c for c in d.columns if c not in ID and c not in SKIP]
t = d[ID].rename(columns={"isocode": "iso3"}).copy()
for g in groups:
    t[g] = (d[g] == 1).astype(int)
t["ifscode"] = t["ifscode"].astype(int)
(out / "country_groups.csv").write_text(f"# Built from {Path(src).name} by build_country_groups.py\n"
                                        + t.to_csv(index=False))
labels = pd.DataFrame({"group": groups, "label": [LABELS.get(g, "label to confirm") for g in groups],
                       "n_countries": [int(t[g].sum()) for g in groups]})
labels.to_csv(out / "group_labels.csv", index=False)
print(len(t), "countries,", len(groups), "groups")
