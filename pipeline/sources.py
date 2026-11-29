"""Fetchers for every series on the Nigeria dashboard.

Each fetcher returns a tidy pandas DataFrame indexed by date (daily series) or by
the first day of the period (monthly / annual series). All network access lives
here so the refresh job and the verification script share exactly the same code.

Primary sources
---------------
* Central Bank of Nigeria (CBN) public JSON API, https://www.cbn.gov.ng/api/...
    - GetAllExchangeRates      official NGN/USD rate (daily)
    - GetAllReserves           gross external reserves (daily)
    - GetAllMoneyMarketIndicators  MPR, T-bill, interbank call rate (monthly)
    - GetAllInflationRates     NBS CPI inflation, republished by CBN (monthly)
    - GetAllDailyCrude         Bonny Light crude price (daily)
    - GetAllCrudeOilPrices     crude production and exports (monthly)
* IMF SDMX 3.0 API, CPI dataset (consumer price indices for NGA and USA, monthly)
* IMF World Economic Outlook (WEO) via the same SDMX API (real GDP growth, annual)
* U.S. Treasury daily par yield curve (3-month), FRED DTB3 as fallback
"""

from __future__ import annotations

import io
import json
from typing import Callable

import pandas as pd
import requests

TIMEOUT = 90
# Browser-like UA: the IMF DataMapper API returns 403 to bare clients.
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"
)
# FRED does the opposite: it stalls requests that claim to be a browser.
PLAIN_UA = "nigeria-macro-dashboard/1.0 (python-requests)"
CBN_API = "https://www.cbn.gov.ng/api"
IMF_SDMX = "https://api.imf.org/external/sdmx/3.0"
FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv"

START_DATE = "2010-01-01"


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _get(url: str, **kw) -> requests.Response:
    headers = {"User-Agent": UA}
    headers.update(kw.pop("headers", {}))
    r = requests.get(url, headers=headers, timeout=TIMEOUT, **kw)
    r.raise_for_status()
    return r


def cbn(endpoint: str) -> list[dict]:
    """Download one CBN API endpoint (returns a list of records)."""
    data = _get(f"{CBN_API}/{endpoint}").json()
    if not isinstance(data, list) or not data:
        raise ValueError(f"CBN {endpoint}: unexpected payload")
    return data


def _num(x) -> float:
    try:
        x = str(x).strip().replace(",", "")
        return float(x) if x not in ("", "None", "nan") else float("nan")
    except ValueError:
        return float("nan")


def _month_start(year, month) -> pd.Timestamp:
    return pd.Timestamp(year=int(year), month=int(month), day=1)


# ---------------------------------------------------------------------------
# 1. Official exchange rate (CBN, daily)
# ---------------------------------------------------------------------------
def fetch_fx() -> pd.DataFrame:
    """Official NGN per USD (CBN central rate), daily.

    Quotation: naira per one U.S. dollar (indirect quote from the Nigerian side).
    A higher number = weaker naira.
    """
    rows = [
        r for r in cbn("GetAllExchangeRates")
        if str(r.get("currency", "")).strip().upper() == "US DOLLAR"
    ]
    df = pd.DataFrame(
        {
            "date": pd.to_datetime([r["ratedate"] for r in rows], errors="coerce"),
            "ngn_per_usd": [_num(r["centralrate"]) for r in rows],
            "ngn_per_usd_buying": [_num(r["buyingrate"]) for r in rows],
            "ngn_per_usd_selling": [_num(r["sellingrate"]) for r in rows],
        }
    )
    df = (
        df.dropna(subset=["date", "ngn_per_usd"])
        .query("ngn_per_usd > 0")
        .drop_duplicates("date", keep="last")
        .sort_values("date")
    )
    return df[df["date"] >= START_DATE].reset_index(drop=True)


# ---------------------------------------------------------------------------
# 2. Inflation (NBS CPI, published by CBN, monthly)
# ---------------------------------------------------------------------------
def fetch_inflation() -> pd.DataFrame:
    rows = cbn("GetAllInflationRates")
    df = pd.DataFrame(
        {
            "date": [_month_start(r["tyear"], r["tmonth"]) for r in rows],
            "headline_yoy": [_num(r["allItemsYearOn"]) for r in rows],
            "food_yoy": [_num(r["foodYearOn"]) for r in rows],
            "core_yoy": [_num(r["allItemsLessFrmProdAndEnergyYearOn"]) for r in rows],
            "headline_12m_avg": [_num(r["allItemsAverage"]) for r in rows],
        }
    )
    df = df.dropna(subset=["headline_yoy"]).drop_duplicates("date", keep="last")
    df = df.sort_values("date")
    return df[df["date"] >= START_DATE].reset_index(drop=True)


# ---------------------------------------------------------------------------
# 3. Interest rates (CBN monthly + U.S. T-bill from FRED)
# ---------------------------------------------------------------------------
def fetch_fred(series_id: str) -> pd.Series:
    text = _get(FRED_CSV, params={"id": series_id}, headers={"User-Agent": PLAIN_UA}).text
    raw = pd.read_csv(io.StringIO(text))
    raw.columns = ["date", "value"]
    raw["date"] = pd.to_datetime(raw["date"])
    raw["value"] = pd.to_numeric(raw["value"], errors="coerce")
    return raw.dropna().set_index("date")["value"]


def fetch_rates() -> pd.DataFrame:
    rows = cbn("GetAllMoneyMarketIndicators")
    df = pd.DataFrame(
        {
            "date": [_month_start(r["tyear"], r["tmonth"]) for r in rows],
            "mpr": [_num(r["mpr"]) for r in rows],
            "ng_tbill": [_num(r["treasuryBill"]) for r in rows],
            "interbank_call": [_num(r["interBankCallRate"]) for r in rows],
            "prime_lending": [_num(r["primeLending"]) for r in rows],
        }
    )
    df = df.drop_duplicates("date", keep="last").sort_values("date")
    return df[df["date"] >= START_DATE].reset_index(drop=True)


TREASURY_CSV = (
    "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
    "daily-treasury-rates.csv/{y}/all?type=daily_treasury_yield_curve&field_tdr_date_value={y}&page&_format=csv"
)


def fetch_us_rates() -> pd.DataFrame:
    """U.S. 3-month rate, monthly average of daily data.

    Primary: U.S. Treasury daily par yield curve, "3 Mo" constant-maturity yield.
    Fallback: FRED DTB3 (Fed H.15 3-month bill, secondary market) if Treasury fails.
    """
    try:
        frames = []
        for y in range(pd.Timestamp(START_DATE).year, pd.Timestamp.today().year + 1):
            raw = pd.read_csv(io.StringIO(_get(TREASURY_CSV.format(y=y)).text))
            frames.append(raw[["Date", "3 Mo"]])
        daily = pd.concat(frames)
        daily["Date"] = pd.to_datetime(daily["Date"], format="%m/%d/%Y")
        s = daily.dropna().set_index("Date")["3 Mo"].astype(float).sort_index()
        source = "treasury"
    except Exception:
        s = fetch_fred("DTB3")
        source = "fred_dtb3"
    out = s.resample("MS").agg(["mean", "count"]).rename(columns={"mean": "us_3m", "count": "n_days"})
    out = out[out["n_days"] > 0].reset_index().rename(columns={"Date": "date", "index": "date"})
    out.columns = ["date", "us_3m", "n_days"]
    out["source"] = source
    return out[out["date"] >= START_DATE].reset_index(drop=True)


# ---------------------------------------------------------------------------
# 4. Gross external reserves (CBN, daily)
# ---------------------------------------------------------------------------
def fetch_reserves() -> pd.DataFrame:
    rows = cbn("GetAllReserves")
    df = pd.DataFrame(
        {
            "date": pd.to_datetime([r["moveDate"] for r in rows], format="%d/%m/%Y", errors="coerce"),
            "gross_usd_bn": [_num(r["gross"]) / 1e9 for r in rows],
            "liquid_usd_bn": [_num(r["liquid"]) / 1e9 for r in rows],
        }
    )
    df = df.dropna(subset=["date", "gross_usd_bn"]).query("gross_usd_bn > 0")
    df = df.drop_duplicates("date", keep="last").sort_values("date")
    return df[df["date"] >= START_DATE].reset_index(drop=True)


# ---------------------------------------------------------------------------
# 5. Oil: Bonny Light price (daily) and production / exports (monthly), CBN
# ---------------------------------------------------------------------------
def fetch_oil_price() -> pd.DataFrame:
    rows = cbn("GetAllDailyCrude")
    df = pd.DataFrame(
        {
            "date": pd.to_datetime([r["postDate"] for r in rows], format="%d/%m/%Y", errors="coerce"),
            "bonny_light_usd": [_num(r["crudeOilPrice"]) for r in rows],
        }
    )
    df = df.dropna().query("bonny_light_usd > 0").drop_duplicates("date", keep="last")
    df = df.sort_values("date")
    return df[df["date"] >= START_DATE].reset_index(drop=True)


def fetch_oil_production() -> pd.DataFrame:
    rows = cbn("GetAllCrudeOilPrices")
    df = pd.DataFrame(
        {
            "date": [_month_start(r["tyear"], r["tmonth"]) for r in rows],
            "production_mbpd": [_num(r["domProd"]) for r in rows],
            "exports_mbpd": [_num(r["crudeOilExp"]) for r in rows],
            "bonny_light_monthly_usd": [_num(r["crudeOilPrice"]) for r in rows],
        }
    )
    df = df.drop_duplicates("date", keep="last").sort_values("date")
    return df[df["date"] >= START_DATE].reset_index(drop=True)


# ---------------------------------------------------------------------------
# 6. Prices for the real exchange rate (IMF CPI, monthly)
# ---------------------------------------------------------------------------
def _imf_series(flow: str, key: str, start: str = "2009-01", agency: str = "IMF.STA") -> pd.Series:
    url = f"{IMF_SDMX}/data/dataflow/{agency}/{flow}/+/{key}"
    payload = _get(
        url,
        headers={"Accept": "application/vnd.sdmx.data+json;version=2.0.0"},
        params={"c[TIME_PERIOD]": f"ge:{start}"},
    ).json()
    data = payload["data"]
    periods = [v["value"] for v in data["structures"][0]["dimensions"]["observation"][0]["values"]]
    series = data["dataSets"][0]["series"]
    body = next(iter(series.values()))
    obs = {}
    for pos, vals in body.get("observations", {}).items():
        if vals and vals[0] not in (None, "", "NaN"):
            p = periods[int(pos)].replace("-M", "-")  # "2024-M01" or "2024"
            obs[pd.Timestamp(p + "-01" if len(p) == 7 else p + "-01-01")] = float(vals[0])
    return pd.Series(obs, dtype="float64").sort_index()


def fetch_prices(inflation: pd.DataFrame | None = None) -> pd.DataFrame:
    """Monthly CPI for Nigeria and the U.S. (IMF) plus a linked Nigeria index.

    NBS rebased the Nigerian CPI in January 2025 (new base 2024 = 100, new basket
    weights). The IMF publishes the history on the new base, but the level drops
    from 113.9 (Dec-2024) to 110.7 (Jan-2025) because of the method change. To make
    sure the level series is consistent with NBS's published inflation rate across
    the break, we link the post-2025 segment using NBS's January-2025 y/y rate:

        P_link(Jan-25) = P(Jan-24) * (1 + yoy_Jan25 / 100)
        P_link(t)      = P(t) * P_link(Jan-25) / P(Jan-25)      for t >= Jan-25

    The resulting factor is reported in the metadata (it is ~1.0000, i.e. the IMF
    series is already consistent with NBS's published rates).
    """
    nga = _imf_series("CPI", "NGA.CPI._T.IX.M")
    usa = _imf_series("CPI", "USA.CPI._T.IX.M")
    df = pd.concat({"cpi_nga_imf": nga, "cpi_usa_imf": usa}, axis=1).sort_index()

    if inflation is None:
        inflation = fetch_inflation()
    yoy = inflation.set_index("date")["headline_yoy"]

    brk = pd.Timestamp("2025-01-01")
    linked = df["cpi_nga_imf"].copy()
    factor = 1.0
    if brk in df.index and pd.Timestamp("2024-01-01") in df.index and brk in yoy.index:
        p_link = df.at[pd.Timestamp("2024-01-01"), "cpi_nga_imf"] * (1 + yoy[brk] / 100)
        factor = p_link / df.at[brk, "cpi_nga_imf"]
        linked.loc[linked.index >= brk] = linked.loc[linked.index >= brk] * factor
    df["cpi_nga_linked"] = linked
    df["link_factor"] = float(factor)
    df.index.name = "date"
    df = df.reset_index()
    return df[df["date"] >= START_DATE].reset_index(drop=True)


# ---------------------------------------------------------------------------
# 7. Real GDP growth (IMF World Economic Outlook, annual)
# ---------------------------------------------------------------------------
def fetch_gdp() -> pd.DataFrame:
    """Real GDP growth and current account (% of GDP), IMF WEO via the SDMX API."""
    g = _imf_series("WEO", "NGA.NGDP_RPCH.A", start="2010", agency="IMF.RES")
    ca = _imf_series("WEO", "NGA.BCA_NGDPD.A", start="2010", agency="IMF.RES")
    df = pd.concat({"real_gdp_growth": g, "current_account_pct_gdp": ca}, axis=1)
    df.index.name = "date"
    df = df.reset_index()
    df["year"] = df["date"].dt.year
    # The WEO mixes history and projections; the current year and later are
    # IMF estimates/projections. Flag them so the chart can style them apart.
    df["is_projection"] = df["year"] >= pd.Timestamp.today().year
    return df[df["year"] >= 2010].reset_index(drop=True)


FETCHERS: dict[str, Callable[[], pd.DataFrame]] = {
    "fx": fetch_fx,
    "inflation": fetch_inflation,
    "rates": fetch_rates,
    "us_rates": fetch_us_rates,
    "reserves": fetch_reserves,
    "oil_price": fetch_oil_price,
    "oil_production": fetch_oil_production,
    "prices": fetch_prices,
    "gdp": fetch_gdp,
}


if __name__ == "__main__":  # quick smoke test
    for name, fn in FETCHERS.items():
        d = fn()
        print(name, d.shape, d.iloc[-1].to_dict())
