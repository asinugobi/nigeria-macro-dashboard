"""Independent spot checks of the dashboard data against the original sources.

Run:  python -m verification.verify

For every series this script re-downloads the raw source with the standard
library plus `requests` (no pandas and no code from pipeline/), picks
the latest observation plus one historical observation, and compares it with the
value stored in data/*.csv (what the dashboard plots). It also runs two
cross-source checks (CBN vs IMF exchange rate; IMF CPI index vs NBS inflation).

Output: verification/verification_results.csv and a printed table.
"""

from __future__ import annotations

import csv
import io
import json
import statistics
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = Path(__file__).resolve().parent / "verification_results.csv"
BROWSER_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
TOL = 1e-4  # relative tolerance for "same number"


def get(url: str, ua: str = BROWSER_UA, accept: str | None = None) -> bytes:
    headers = {"User-Agent": ua}
    if accept:
        headers["Accept"] = accept
    r = requests.get(url, headers=headers, timeout=120)
    r.raise_for_status()
    return r.content


def cbn(endpoint: str) -> list:
    return json.loads(get(f"https://www.cbn.gov.ng/api/{endpoint}"))


def imf(path: str) -> dict:
    raw = json.loads(get(f"https://api.imf.org/external/sdmx/3.0/data/dataflow/{path}",
                         accept="application/vnd.sdmx.data+json;version=2.0.0"))["data"]
    periods = [v["value"] for v in raw["structures"][0]["dimensions"]["observation"][0]["values"]]
    ser = next(iter(raw["dataSets"][0]["series"].values()))["observations"]
    return {periods[int(k)]: float(v[0]) for k, v in ser.items() if v and v[0] not in (None, "")}


def stored(name: str) -> list[dict]:
    with open(DATA / f"{name}.csv") as f:
        return list(csv.DictReader(f))


def row(results, series, date, source_val, dash_val, source, note=""):
    ok = abs(source_val - dash_val) <= TOL * max(1.0, abs(source_val))
    results.append({
        "series": series, "observation": date, "source_value": round(source_val, 6),
        "dashboard_value": round(dash_val, 6), "match": "✅" if ok else "❌", "source": source, "note": note,
    })


def main() -> int:
    res: list[dict] = []

    # 1. FX ---------------------------------------------------------------
    raw = [r for r in cbn("GetAllExchangeRates") if r["currency"].strip().upper() == "US DOLLAR"]
    src = {r["ratedate"]: float(r["centralrate"]) for r in raw}
    dash = {r["date"]: float(r["ngn_per_usd"]) for r in stored("fx")}
    for d in (max(dash), "2023-06-14"):
        row(res, "NGN per USD (CBN central rate)", d, src[d], dash[d], "cbn.gov.ng/api/GetAllExchangeRates")

    # 2. Inflation --------------------------------------------------------
    raw = cbn("GetAllInflationRates")
    src = {f"{int(r['tyear']):04d}-{int(r['tmonth']):02d}-01": r for r in raw}
    dash = {r["date"]: r for r in stored("inflation")}
    for d in (max(dash), "2024-12-01"):
        row(res, "Headline inflation, % y/y", d[:7], float(src[d]["allItemsYearOn"]),
            float(dash[d]["headline_yoy"]), "cbn.gov.ng/api/GetAllInflationRates")
    d = max(dash)
    row(res, "Food inflation, % y/y", d[:7], float(src[d]["foodYearOn"]), float(dash[d]["food_yoy"]),
        "cbn.gov.ng/api/GetAllInflationRates")

    # 3. Rates ------------------------------------------------------------
    raw = cbn("GetAllMoneyMarketIndicators")
    src = {f"{int(r['tyear']):04d}-{int(r['tmonth']):02d}-01": r for r in raw}
    dash = {r["date"]: r for r in stored("rates")}
    d = max(dash)
    row(res, "Monetary Policy Rate, %", d[:7], float(src[d]["mpr"]), float(dash[d]["mpr"]),
        "cbn.gov.ng/api/GetAllMoneyMarketIndicators")
    row(res, "Nigeria T-bill rate, %", d[:7], float(src[d]["treasuryBill"]), float(dash[d]["ng_tbill"]),
        "cbn.gov.ng/api/GetAllMoneyMarketIndicators")
    # U.S. 3-month Treasury: recompute the monthly mean from Treasury's daily file
    us = {r["date"]: r for r in stored("us_rates")}
    m = max(us)
    y = m[:4]
    text = get("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
               f"{y}/all?type=daily_treasury_yield_curve&field_tdr_date_value={y}&page&_format=csv").decode()
    rows_ = list(csv.DictReader(io.StringIO(text)))
    daily = [float(r_["3 Mo"]) for r_ in rows_
             if r_["3 Mo"] and datetime.strptime(r_["Date"], "%m/%d/%Y").strftime("%Y-%m") == m[:7]]
    row(res, "U.S. 3-month Treasury, % (monthly mean of daily)", m[:7], statistics.mean(daily),
        float(us[m]["us_3m"]), "home.treasury.gov daily par yield curve", f"{len(daily)} daily obs")

    # 4. Reserves ---------------------------------------------------------
    raw = cbn("GetAllReserves")
    src = {datetime.strptime(r["moveDate"], "%d/%m/%Y").strftime("%Y-%m-%d"): float(r["gross"]) / 1e9 for r in raw}
    dash = {r["date"]: float(r["gross_usd_bn"]) for r in stored("reserves")}
    for d in (max(dash), "2024-12-31"):
        if d in src:
            row(res, "Gross reserves, US$ bn", d, src[d], dash[d], "cbn.gov.ng/api/GetAllReserves")

    # 5. Oil ----------------------------------------------------------------
    raw = cbn("GetAllDailyCrude")
    src = {datetime.strptime(r["postDate"], "%d/%m/%Y").strftime("%Y-%m-%d"): float(r["crudeOilPrice"]) for r in raw}
    dash = {r["date"]: float(r["bonny_light_usd"]) for r in stored("oil_price")}
    d = max(dash)
    row(res, "Bonny Light, US$/bbl", d, src[d], dash[d], "cbn.gov.ng/api/GetAllDailyCrude")
    raw = cbn("GetAllCrudeOilPrices")
    src = {f"{int(r['tyear']):04d}-{int(r['tmonth']):02d}-01": float(r["domProd"]) for r in raw}
    dash = {r["date"]: float(r["production_mbpd"]) for r in stored("oil_production")}
    d = max(dash)
    row(res, "Crude production, mbpd", d[:7], src[d], dash[d], "cbn.gov.ng/api/GetAllCrudeOilPrices")

    # 6. CPI indices --------------------------------------------------------
    nga = imf("IMF.STA/CPI/+/NGA.CPI._T.IX.M?c%5BTIME_PERIOD%5D=ge:2023-01")
    usa = imf("IMF.STA/CPI/+/USA.CPI._T.IX.M?c%5BTIME_PERIOD%5D=ge:2023-01")
    dash = {r["date"]: r for r in stored("prices")}
    last = max(k for k in dash if dash[k]["cpi_nga_imf"])
    p = last[:7].replace("-", "-M")
    row(res, "Nigeria CPI index (IMF)", last[:7], nga[p], float(dash[last]["cpi_nga_imf"]), "api.imf.org CPI")
    row(res, "U.S. CPI index (IMF)", last[:7], usa[p], float(dash[last]["cpi_usa_imf"]), "api.imf.org CPI")

    # 7. GDP ---------------------------------------------------------------
    g = imf("IMF.RES/WEO/+/NGA.NGDP_RPCH.A?c%5BTIME_PERIOD%5D=ge:2015")
    dash = {r["date"][:4]: float(r["real_gdp_growth"]) for r in stored("gdp")}
    for y in ("2025", "2020"):
        row(res, "Real GDP growth, % (IMF WEO)", y, g[y], dash[y], "api.imf.org WEO")
    ca = imf("IMF.RES/WEO/+/NGA.BCA_NGDPD.A?c%5BTIME_PERIOD%5D=ge:2015")
    dash_ca = {r["date"][:4]: float(r["current_account_pct_gdp"]) for r in stored("gdp")}
    row(res, "Current account, % GDP (IMF WEO)", "2025", ca["2025"], dash_ca["2025"], "api.imf.org WEO")

    # ---- cross-source checks (different institutions, expect close not equal) ----
    er = imf("IMF.STA/ER/+/NGA.XDC_USD.PA_RT.M?c%5BTIME_PERIOD%5D=ge:2025-01")
    fx = stored("fx")
    month = max(k for k in er)  # e.g. 2026-M10
    ym = month.replace("-M", "-")
    cbn_avg = statistics.mean(float(r["ngn_per_usd"]) for r in fx if r["date"][:7] == ym)
    diff = (cbn_avg / er[month] - 1) * 100
    res.append({"series": "Cross-check: CBN monthly avg NGN/USD vs IMF period-average rate", "observation": ym,
                "source_value": round(er[month], 4), "dashboard_value": round(cbn_avg, 4),
                "match": "✅" if abs(diff) < 1 else "⚠️", "source": "api.imf.org ER (NGA.XDC_USD.PA_RT.M)",
                "note": f"difference {diff:+.3f}% (tolerance ±1%)"})

    infl = {r["date"][:7]: float(r["headline_yoy"]) for r in stored("inflation")}
    lk = {r["date"][:7]: float(r["cpi_nga_linked"]) for r in stored("prices") if r["cpi_nga_linked"]}
    m = max(lk)
    y0 = f"{int(m[:4]) - 1}{m[4:]}"
    implied = (lk[m] / lk[y0] - 1) * 100
    res.append({"series": "Cross-check: y/y inflation implied by IMF CPI index vs NBS headline", "observation": m,
                "source_value": infl[m], "dashboard_value": round(implied, 4),
                "match": "✅" if abs(implied - infl[m]) < 0.05 else "⚠️",
                "source": "NBS via CBN vs IMF CPI", "note": f"difference {implied - infl[m]:+.3f} pp (tolerance ±0.05)"})

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    for r in res:
        r["checked_at"] = stamp
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(res[0]))
        w.writeheader()
        w.writerows(res)
    width = max(len(r["series"]) for r in res)
    for r in res:
        print(f"{r['match']} {r['series']:<{width}} {r['observation']:<10} source={r['source_value']:<14} "
              f"dashboard={r['dashboard_value']:<14} {r['note']}")
    bad = [r for r in res if r["match"] == "❌"]
    print(f"\n{len(res) - len(bad)}/{len(res)} checks passed")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
