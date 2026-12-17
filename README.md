# Nigeria Macro Monitor

A Streamlit dashboard that tracks Nigeria's economy and **updates itself every day** from primary sources
(Central Bank of Nigeria, National Bureau of Statistics, IMF, U.S. Treasury).

**Question it answers:** *Is the naira stabilizing and is inflation coming down after the June-2023 FX unification
and the Central Bank of Nigeria's tightening cycle?*

- **Live dashboard:** https://nigeria-macro-monitor.streamlit.app
- **Repository:** https://github.com/asinugobi/nigeria-macro-dashboard
- **Assignment write-up (prompt, screenshots, verification):** [WRITEUP.md](WRITEUP.md) · [PDF](Nigeria%20Country%20Dashboard%20Submission.pdf)
- **Automatic refresh:** [GitHub Actions → Refresh data](https://github.com/asinugobi/nigeria-macro-dashboard/actions/workflows/refresh.yml) (daily, 17:00 UTC / 18:00 WAT)

---

## 1. How to use the dashboard

Open https://nigeria-macro-monitor.streamlit.app. If it shows *"This app has gone to sleep"*, click
**"Yes, get this app back up!"** and wait ~30 seconds (free Streamlit apps sleep after a few days without visitors;
the data in the repo keep refreshing regardless).

| Where | What you see / can do |
|---|---|
| **Header** | **Last successful data refresh** (date and time in WAT and UTC), last refresh attempt, and how many of the 9 datasets refreshed OK. This is separate from each chart's **latest observation date**. |
| **KPI row** | Latest NGN/USD, headline inflation, MPR, real policy rate, gross reserves, Bonny Light price — each labelled with its own observation date. |
| **Sidebar → Sample start** | Changes the start date of every chart and the base period of the real-exchange-rate index (default Jan 2019). |
| **Sidebar → Mark policy events** | Shows/hides the dotted lines for the June-2023 FX unification and the Jan-2025 CPI rebasing. |
| **Sidebar → Fetch latest data now** | Runs the same refresh job as the scheduler, inside the app, and reloads. |
| **📈 Dashboard tab** | 8 indicator panels. Under each: units, frequency, latest observation, source link, and the transformation applied. |
| **🧭 What the data say** | Short answer to the question; numbers are computed from the latest data on every load. |
| **📚 Data & sources** | Source table (with API endpoints), exchange-rate convention, CSV downloads (raw and derived). |
| **✅ Refresh & verification** | Per-dataset refresh status, the refresh log, and the source spot-check table. |
| **🧮 Method** | Why each indicator, the formulas, the sample period and the refresh design. |

## 2. Indicators

| # | Indicator | Source (primary) | Frequency | Units / convention | Transformation |
|---|---|---|---|---|---|
| 1 | Official exchange rate | CBN `api/GetAllExchangeRates` (US DOLLAR, central rate) | Daily | **₦ per US$** — a rise = naira depreciation | none (monthly average used in 4 and 5) |
| 2 | CPI inflation: headline, food, core | NBS, published by CBN `api/GetAllInflationRates` | Monthly | % y/y | none; Jan-2025 rebasing flagged |
| 3 | MPR, T-bill rate, **real MPR** | CBN `api/GetAllMoneyMarketIndicators` | Monthly | % p.a. | real MPR = MPR − headline y/y inflation |
| 4 | Interest-parity check | CBN T-bill; U.S. Treasury daily par yield curve (3 Mo) | Monthly | % p.a. | NG T-bill − US 3-m yield vs. realized NGN depreciation over the next 12 months |
| 5 | **Real exchange rate** vs. U.S. | CBN FX + IMF CPI (NGA, USA) via IMF SDMX API | Monthly | index, sample average = 100 | q = S·P_US/P_NG, rebased; NGA CPI linked across the 2025 rebasing |
| 6 | Gross external reserves | CBN `api/GetAllReserves` | Daily | US$ bn | ÷ 10⁹ |
| 7 | Bonny Light price and crude production | CBN `api/GetAllDailyCrude`, `api/GetAllCrudeOilPrices` | Daily / Monthly | US$/bbl; million bbl/day | none |
| 8 | Real GDP growth and current account | IMF World Economic Outlook via IMF SDMX API | Annual | % change; % of GDP | none; projections hatched |

These follow the FINC-470 framework: nominal exchange rate and its drivers (reserves, oil, current account),
purchasing power parity / real exchange rate, the Fisher effect and real rates, uncovered interest parity, and growth.

## 3. How the automatic refresh works

```
GitHub Actions (cron 0 17 * * *)  ──►  python -m pipeline.refresh  ──►  data/*.csv, data/metadata.json, data/refresh_log.csv
                                     python -m verification.verify ──►  verification/verification_results.csv
                                     git commit + push  ──►  Streamlit Cloud redeploys automatically ──► dashboard shows new data
```

- Each dataset is downloaded, **validated** (non-empty, values inside a plausible range, no duplicate dates, row count
  not down >10 %) and only then saved. A failure keeps the previous file and is written to the log, so the
  "last successful refresh" time stays truthful.
- `data/metadata.json` stores, per dataset: source, units, frequency, **latest observation**, **last successful refresh**,
  last attempt and status. The app reads it for the header and captions.
- `data/refresh_log.csv` is an append-only log of every run (one row per dataset). "no new data at source" means the
  refresh succeeded but the source had not published anything new.

## 4. Managing the dashboard

### Run a refresh now
- **From GitHub:** repo → **Actions** → **Refresh data** → **Run workflow** → *main* → **Run workflow**.
  (CLI: `gh workflow run refresh.yml -R asinugobi/nigeria-macro-dashboard`.)
- **From the app:** sidebar → **Fetch latest data now** (refreshes the running app; the scheduled job keeps the repo copy current).

### Check that refreshes are happening
- Dashboard header → *Last successful data refresh*.
- **✅ Refresh & verification** tab → status table and log.
- GitHub → **Actions** tab: each run shows the per-dataset table; failures email the repo owner.
- Commit history: the bot commits `Data refresh YYYY-MM-DD HH:MM UTC`.

### Change the schedule
Edit the `cron` line in [.github/workflows/refresh.yml](.github/workflows/refresh.yml) (UTC). Example: twice a day →
`- cron: "0 7,17 * * *"`. GitHub disables scheduled workflows after 60 days with no repository activity; the daily
data commits count as activity, but if it is ever disabled, re-enable it in the Actions tab.

### Add or change an indicator
1. Add a fetcher in [pipeline/sources.py](pipeline/sources.py) returning a DataFrame with a `date` column, and register it in `FETCHERS`.
2. Add its metadata (title, units, frequency, source, key column, valid range) in [pipeline/catalog.py](pipeline/catalog.py).
3. Add a panel in [app.py](app.py) and a spot check in [verification/verify.py](verification/verify.py).

### Streamlit Cloud administration
[share.streamlit.io](https://share.streamlit.io) → *My apps* → `nigeria-macro-monitor` → **⋮** to **Reboot**, view
**Logs**, change **Settings**, or **Delete**. The app redeploys automatically on every push to `main`.

### If a source breaks
The Actions run log and the app's *Refresh & verification* tab show which dataset failed and why. The dashboard keeps
showing the last good data. Common fixes: an endpoint renamed (update the URL in `pipeline/sources.py`) or a
column renamed (update the field name). FRED blocks GitHub-hosted runners, so the U.S. rate comes from the
U.S. Treasury directly (FRED DTB3 is only a fallback).

## 5. Run locally

```bash
git clone https://github.com/asinugobi/nigeria-macro-dashboard.git
cd nigeria-macro-dashboard
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pipeline.refresh        # pull fresh data (optional; data/ is already populated)
python -m verification.verify     # spot-check against the sources
streamlit run app.py              # opens http://localhost:8501
```

Tests: `pip install pytest && pytest -q`.

## 6. Repository layout

```
app.py                       Streamlit dashboard
pipeline/sources.py          one fetcher per dataset (CBN, IMF, U.S. Treasury)
pipeline/catalog.py          units, frequency, source, validation range per dataset
pipeline/refresh.py          refresh + validation + metadata + log
verification/verify.py       independent spot checks vs. the original sources
data/                        refreshed CSVs, metadata.json, refresh_log.csv
.github/workflows/refresh.yml  daily scheduled refresh
docs/screenshots/            dashboard and source screenshots used in WRITEUP.md
tests/                       unit tests for the transformations
```

## 7. Notes and caveats

- **Exchange-rate quote:** naira per U.S. dollar throughout. The real exchange rate uses the same orientation, so a
  rise means the naira got cheaper in real terms.
- **CPI rebasing:** NBS moved the CPI to base 2024 = 100 with new weights in January 2025. Inflation fell ~7 pp that
  month for statistical reasons; charts mark the break.
- **Release lags:** inflation and CBN monthly series lag ~1 month; IMF CPI ~3 months (limits the RER chart); IMF WEO
  is updated in April and October.
- The CBN T-bill rate is CBN's monthly money-market figure; the U.S. rate is the Treasury 3-month par (bond-equivalent)
  yield, so the differential is approximate.

## License

Copyright (c) 2026 Obinna Charles Asinugo. All rights reserved.

This is proprietary software. No permission is granted to copy, modify, distribute or use it without written permission. See [LICENSE](LICENSE).
