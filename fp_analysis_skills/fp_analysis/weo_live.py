"""Direct WEO Live retrieval for the regular-update chart skills.

The chart skills always rebuild their charts from the current WEO Live database
(``IMF.RES.WEO:WEO_LIVE``), never from a saved file, so a rerun after a WEO update refreshes the
chart. The query is the one used by the FM conjunctural scripts (``retrieveWEOData.py``): an empty
country segment returns every country and aggregate, ``<CODE1+CODE2>`` the indicators, ``A`` annual.
"""

from __future__ import annotations

from typing import Any, Callable, Iterable

import pandas as pd

from .panel import to_annual_panel

WEO_LIVE = "IMF.RES.WEO:WEO_LIVE"

Fetcher = Callable[[str, str, str | None, str | None], pd.DataFrame]


class WeoLiveError(RuntimeError):
    """WEO Live returned nothing usable for the request."""


def default_fetcher(database: str, key: str, start: str | None, end: str | None) -> pd.DataFrame:
    """Query iData with the IMF-managed imf_datatools package (needs an authorized session)."""
    from imf_datatools import idata_utilities  # IMF-distributed; not on PyPI

    idata_utilities.PRIVATE = True  # WEO Live is a private database
    return idata_utilities.get_idata_data(database, key=key, start=start, end=end, longformat=True)


def weo_key(indicators: Iterable[str], countries: Iterable[str] | None = None, frequency: str = "A") -> str:
    """``COUNTRY.INDICATOR.FREQUENCY``; an empty country segment means all countries."""
    codes = "+".join(dict.fromkeys(str(code).strip().upper() for code in indicators))
    areas = "+".join(dict.fromkeys(str(code).strip().upper() for code in countries)) if countries else ""
    return f"{areas}.{codes}.{frequency}"


def fetch_panel(indicators: Iterable[str], start_year: int | None = None, end_year: int | None = None,
                fetcher: Fetcher | None = None) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Fetch annual WEO Live series for all countries; return (country-year panel, lineage).

    The panel has ``country`` (WEO Live area code, ISO3 for countries), ``year`` and one column per
    indicator. Raises WeoLiveError when the query returns nothing or an indicator is absent.
    """
    codes = list(dict.fromkeys(str(code).strip().upper() for code in indicators))
    key = weo_key(codes)
    fetcher = fetcher or default_fetcher
    frame = fetcher(WEO_LIVE, key, None, None)
    if frame is None or len(frame) == 0:
        raise WeoLiveError(f"WEO Live returned no data for key {key!r}. This may be an access/session issue "
                           "(iData sign-in) rather than proof that the series do not exist.")
    if getattr(frame.index, "name", None):
        frame = frame.reset_index()
    panel = to_annual_panel(frame)
    absent = [code for code in codes if code not in panel.columns or panel[code].notna().sum() == 0]
    if absent:
        raise WeoLiveError(f"WEO Live returned no observations for {absent} (key {key!r}). Check the indicator "
                           "codes in the WEO Live INDICATOR list.")
    if start_year is not None:
        panel = panel[panel["year"] >= int(start_year)]
    if end_year is not None:
        panel = panel[panel["year"] <= int(end_year)]
    panel = panel.reset_index(drop=True)
    lineage = {
        "source": "IMF iData", "database": WEO_LIVE, "request": {"key": key, "frequency": "A"},
        "retrieved_at": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"),
        "years": [int(panel["year"].min()), int(panel["year"].max())] if not panel.empty else [],
        "areas": int(panel["country"].nunique()),
    }
    return panel, lineage
