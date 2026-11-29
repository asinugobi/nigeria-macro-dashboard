# Country Dashboard: Nigeria — Submission Write-up

**FINC-470 · Country dashboard assignment · Fall 2026**

| | |
|---|---|
| **Dashboard (live)** | https://nigeria-macro-monitor.streamlit.app |
| **Repository** | https://github.com/asinugobi/nigeria-macro-dashboard |
| **Automatic refresh** | [GitHub Actions workflow “Refresh data”](https://github.com/asinugobi/nigeria-macro-dashboard/actions/workflows/refresh.yml) — daily 17:00 UTC (18:00 WAT) |
| **AI coding agent** | Claude Code (Claude Opus 5.5, `claude-opus-5-5`, Anthropic), desktop app |
| **Date built** | 29–30 November 2026 |

**Question.** *Is the naira stabilizing and is inflation coming down after the June-2023 FX unification and the
Central Bank of Nigeria's (CBN) tightening cycle?*

---

## 1. Your dashboard

### 1.1 Header: refresh time vs. observation dates

![Dashboard header](docs/screenshots/dash_01_header.jpg)

The header shows the **last successful data refresh** (30 Nov 2026, 00:43 WAT / 23:43 UTC in this screenshot) and the
last refresh attempt, **separately** from the **latest observation date** of each series, which is printed in each
KPI label (e.g. *NGN per USD · 27 Nov*, *Headline inflation · Oct 2026*) and under every chart.

### 1.2 The eight indicators

| # | Indicator | Units | Frequency | Source | Latest obs. (at submission) | Transformation |
|---|---|---|---|---|---|---|
| 1 | Official exchange rate | ₦ per US$ (CBN central rate) | Daily | Central Bank of Nigeria | 27 Nov 2026 | none |
| 2 | CPI inflation — headline, food, core | % y/y | Monthly | National Bureau of Statistics (published by CBN) | Oct 2026 | none; Jan-2025 rebasing flagged |
| 3 | Monetary Policy Rate, T-bill rate, real MPR | % p.a. | Monthly | CBN | Oct 2026 | real MPR = MPR − headline inflation |
| 4 | Interest-parity check | % p.a. | Monthly | CBN T-bill; U.S. Treasury 3-month par yield | Oct 2026 / Nov 2026 | NG − US rate vs. realized NGN depreciation over next 12 m |
| 5 | Real exchange rate vs. U.S. | index, sample avg = 100 | Monthly | CBN FX + IMF CPI (Nigeria, U.S.) | Aug 2026 | q = S·P<sub>US</sub>/P<sub>NG</sub>, rebased; CPI linked over rebasing |
| 6 | Gross external reserves | US$ bn | Daily | CBN | 26 Nov 2026 | ÷ 10⁹ |
| 7 | Bonny Light crude price; crude production | US$/bbl; million bbl/day | Daily; Monthly | CBN | 26 Nov 2026; Oct 2026 | none |
| 8 | Real GDP growth; current account | % change; % of GDP | Annual | IMF World Economic Outlook | 2025 (actual), projections to 2031 | none; projections hatched |

**Exchange-rate quotation convention.** Every exchange rate is quoted as **naira per one U.S. dollar** (the price of a
dollar in naira, an indirect quote from Nigeria's point of view). A **rise is a naira depreciation**. The real exchange
rate uses the same orientation (q = S × P<sub>US</sub> / P<sub>NG</sub>), so a rise is a **real depreciation** and a fall
is a real appreciation.

**Sample period.** Data are stored from January 2010. The default view starts in **January 2019**: that shows the
pre-COVID baseline, the multiple-window FX regime (2019–23), the June-2023 unification and devaluations, and the
2024–26 tightening cycle. The sidebar lets the reader move the start date; the RER base period follows it.

**Why these indicators (link to FINC-470).**

| Course concept | Indicator(s) |
|---|---|
| Nominal exchange rate and what supports it (FX supply, reserves, balance of payments) | 1, 6, 7, 8 (current account) |
| Purchasing power parity / real exchange rate | 5 |
| Fisher effect and real interest rates | 3 |
| Uncovered interest parity and the carry trade | 4 |
| Inflation and growth | 2, 8 |

### 1.3 Charts

**Charts 1–2: exchange rate and inflation**

![Exchange rate and inflation](docs/screenshots/dash_02_fx_inflation.jpg)

**Charts 3–4: policy rate, real rate, interest parity**

![Rates and parity](docs/screenshots/dash_03_rates_parity.jpg)

**Charts 5–6: real exchange rate and reserves**

![RER and reserves](docs/screenshots/dash_04_rer_reserves.jpg)

**Charts 7–8: oil and GDP / current account**

![Oil and GDP](docs/screenshots/dash_05_oil_gdp.jpg)

Under every chart the dashboard prints the units, frequency, latest observation date, a link to the source page and
the transformation applied (visible in the screenshots).

### 1.4 Transformations explained

| Transformation | Formula | Why |
|---|---|---|
| Monthly average FX | mean of daily CBN central rates in the month | puts FX on the same monthly frequency as CPI and interest rates |
| 12-month change (KPI) | 100 × (S<sub>t</sub> / S<sub>t−1y</sub> − 1) | year-on-year naira move |
| Real policy rate | MPR<sub>t</sub> − π<sub>t</sub> (headline y/y, same month) | ex-post real rate (Fisher) |
| Interest differential | NG T-bill<sub>t</sub> − US 3-m yield<sub>t</sub> | UIP: expected depreciation |
| Realized depreciation | 100 × (S<sub>t+12</sub> / S<sub>t</sub> − 1) | compare with the differential above; ends 12 months before the latest FX data |
| Real exchange rate | q<sub>t</sub> = S<sub>t</sub> × P<sup>US</sup><sub>t</sub> / P<sup>NG</sup><sub>t</sub>, index = 100 × q<sub>t</sub> / mean(q) over the sample | PPP view; 100 = sample average |
| CPI link (Nigeria) | P(Jan-25) = P(Jan-24) × (1 + π<sub>Jan-25</sub>); later months × same factor | NBS rebased the CPI (2024 = 100) in Jan 2025; the IMF level drops 113.9 → 110.7. The link uses NBS's own published Jan-25 rate. Factor = **1.00003**, i.e. the IMF series is already consistent. |
| Reserves | US$ / 10⁹ | billions |

### 1.5 What the dashboard says (generated from the data)

![What the data say](docs/screenshots/dash_06_what_data_say.jpg)

- **Naira:** after the June-2023 unification the naira went from ₦463/$ to a peak of ₦1,688/$ (20 Nov 2024) and is
  ₦1,367/$ on 27 Nov 2026, **5.3 % stronger than a year earlier**. Volatility of daily moves over the last six months
  (≈5.5 % annualized) is a fraction of 2024's. Reserves rose **$9.4 bn in a year to $54.0 bn**, helped by high oil
  prices (Bonny Light ≈ $97) and a current-account surplus. → **Yes, the nominal rate has stabilized.**
- **Real exchange rate:** the RER index peaked at 185 (Feb 2024) and has fallen to 109 (Aug 2026): with a stable
  nominal rate and ~15 % inflation, the naira is **appreciating in real terms**, eroding the competitiveness the
  devaluations created — the PPP mechanism we studied.
- **Inflation:** headline inflation peaked at 34.8 % (Dec 2024, old base) and is **14.06 % in Oct 2026**, down from
  15.7 % six months earlier; core is 10.8 %, food is still high at 19.1 %. About 7 pp of the 2025 drop is the CPI
  rebasing (statistical), but the post-rebasing trend is still down. → **Yes, inflation is falling, slowly.**
- **Policy:** the MPR (23 % after a 350 bp cut in Sept 2026) is ~9 pp above inflation — a clearly positive real rate,
  versus deeply negative real rates in 2022–24. Interest parity: the NGN–USD T-bill spread (~11 pp) now exceeds
  realized depreciation (the naira *appreciated* 5–12 % over the 12 months after each of Aug–Nov 2025), so the carry trade has been profitable — consistent with
  portfolio inflows supporting the naira.

---

## 2. Your prompt

The dashboard was built with Claude Code in a single session. The prompts I gave, verbatim:

**Prompt 1 (with a screenshot of the assignment page attached):**

> Login into my github account. Let's create a new project for this assignment. See the details of the assignment in
> the screenshot.
>
> The country of focus will be Nigeria. As specified, select 4-8 indicators; however, base these on the course content
> for FINC-470. Make sure to publish the dashboard as a streamlit app. Similar to the previous assignments / projects,
> create a readme with explicit directions on how to access / manage the dashboard. also, similar to previous
> assignments / projects, create an extensive write-up with screenshots, etc. as requested in the assignment.

**Prompt 2 (sent while it was working):**

> interview me for more details as needed

**Interview answers** (Claude asked; I chose):

| Claude's question | My answer |
|---|---|
| May it download the official GitHub CLI and sign in through the browser (device code)? | Yes |
| Central question for the dashboard? | *Naira & inflation stability* — is the post-2023 FX unification + CBN tightening stabilizing the naira and bringing inflation down? |
| Which FINC-470 topics should the indicators draw on? | Exchange rates & parity; monetary policy & inflation; balance of payments; growth & fiscal/sovereign |
| Repo visibility and name? | Public: `nigeria-macro-dashboard` |

I signed in to GitHub myself in the browser and approved the CLI's one-time code; Claude never handled my password.
Claude read my earlier FINC-470 repos (`real-exchange-rate-app`, `intl-cost-of-capital`) to match their README and
write-up style and the course concepts (it could not open Canvas because that needs my NetID login).

**What the agent did with the prompt (summary of the session):**
1. Probed candidate primary sources and found the CBN's public JSON API (`cbn.gov.ng/api/...`) for FX, reserves,
   money-market rates, NBS inflation and crude oil; used the IMF SDMX 3.0 API for CPI levels and WEO GDP; U.S. Treasury
   for the U.S. 3-month rate.
2. Wrote the pipeline (`pipeline/`), the Streamlit app (`app.py`), the validator/refresh log, unit tests, and an
   independent verification script (`verification/verify.py`).
3. Created the GitHub repo, added the scheduled GitHub Actions workflow, ran it, fixed the one source that failed on
   GitHub's servers (below), and deployed to Streamlit Community Cloud.
4. Captured the screenshots in this document and wrote the README.

---

## 3. Evidence of verification

### 3.1 Manual checks: one observation per series against the original source

Each value below was read off the source (screenshot) and compared with the value on the dashboard.

| Series | Observation | Value at source | Value on dashboard | Match | Source screenshot |
|---|---|---|---|---|---|
| NGN per USD (central rate) | 27 Nov 2026 | 1366.9529 | ₦1,367.0 (KPI) / 1366.9529 (CSV, hover) | ✅ | [CBN exchange-rate page](docs/screenshots/src_cbn_fx_page.jpg) |
| Headline inflation | Oct 2026 | 14.06 % | 14.06 % | ✅ | [CBN inflation feed](docs/screenshots/src_cbn_inflation_api.jpg) |
| Food / core inflation | Oct 2026 | 19.13 % / 10.78 % | 19.1 % / 10.8 % | ✅ | same |
| Monetary Policy Rate | Oct 2026 | 23.00 % | 23.00 % | ✅ | [CBN money-market feed](docs/screenshots/src_cbn_money_market_api.jpg) |
| Nigeria T-bill rate | Oct 2026 | 15.47 % | 15.47 % | ✅ | same |
| U.S. 3-month Treasury (daily input) | 2 Nov 2026 | 4.21 % | (monthly mean of daily values, 4.29 % for Nov) | ✅ | [U.S. Treasury yield curve](docs/screenshots/src_treasury_yield_curve.jpg) |
| Gross reserves | 26 Nov 2026 | 53,989,554,207.51 US$ | $54.0 bn (53.9896) | ✅ | [CBN reserves feed](docs/screenshots/src_cbn_reserves_api.png) |
| Bonny Light | 26 Nov 2026 | 97.26 US$/bbl | $97.26 | ✅ | [CBN daily crude feed](docs/screenshots/src_cbn_daily_crude_api.png) |
| Crude production | Oct 2026 | 1.51 mbpd | 1.51 | ✅ | [CBN crude oil feed](docs/screenshots/src_cbn_crude_production_api.png) |
| Nigeria / U.S. CPI index | Aug 2026 | 146.3 / 153.62 | 146.3 / 153.62 | ✅ | IMF SDMX API (automated check, 3.2) |
| Real GDP growth | 2025 | 4.01 % | 4.01 % | ✅ | IMF WEO via SDMX API (automated check, 3.2) |

The CBN exchange-rate table (US DOLLAR row, 27 Nov 2026: buying 1366.4529, **central 1366.9529**, selling 1367.4529):

![CBN FX source](docs/screenshots/src_cbn_fx_page.jpg)

The CBN money-market feed (Oct 2026: `"mpr":"23.00"`, `"treasuryBill":"15.47"`) and inflation feed
(Oct 2026: `"allItemsYearOn":"14.06"`):

![CBN money market feed](docs/screenshots/src_cbn_money_market_api.jpg)
![CBN inflation feed](docs/screenshots/src_cbn_inflation_api.jpg)

Reserves (26 Nov 2026 gross = 53,989,554,207.51), Bonny Light (26 Nov 2026 = 97.26) and production (Oct 2026 = 1.51):

![CBN reserves feed](docs/screenshots/src_cbn_reserves_api.png)
![CBN daily crude feed](docs/screenshots/src_cbn_daily_crude_api.png)
![CBN crude production feed](docs/screenshots/src_cbn_crude_production_api.png)

U.S. Treasury daily par yield curve, 3 Mo column (Nov 2026):

![Treasury](docs/screenshots/src_treasury_yield_curve.jpg)

The CBN's human-readable pages for these series sit behind a consent banner, so the screenshots show the CBN's own
JSON data feeds (`cbn.gov.ng/api/...`) that those pages load — the same numbers, newest record first.

### 3.2 Automated checks (run on every refresh)

`verification/verify.py` re-downloads every series directly from its source, with code that does not reuse the
pipeline, and compares one or two observations per series with the stored data the dashboard plots. It runs inside
the scheduled workflow, and its results are shown in the dashboard's **✅ Refresh & verification** tab.

![Spot checks](docs/screenshots/dash_08_spot_checks.jpg)

Result: **19 / 19 checks passed**, including two **cross-institution checks**:

| Cross-check | Value A | Value B | Difference |
|---|---|---|---|
| CBN monthly-average NGN/USD (Oct 2026) vs. IMF period-average rate | 1338.49 (CBN) | 1338.99 (IMF) | −0.04 % (IMF uses the CBN selling rate, which is 0.50 above central) |
| Inflation implied by IMF CPI index (Aug 2026) vs. NBS headline | 15.391 % | 15.39 % | +0.001 pp — confirms the CPI link across the 2025 rebasing |

Unit tests (`pytest -q`, 4 passed) check the RER formula, the CPI link and the validator.

### 3.3 Successful refresh: screenshot and log

**Scheduled job (GitHub Actions).** Workflow run of 29 Nov 2026 23:38 UTC, all nine datasets `ok`. The source had
not published new values since the previous run, so each line says *no new data at source* — a successful refresh
that produced the same values, as the assignment allows. The bot then committed `Data refresh 2026-11-29 23:39 UTC`.

![GitHub Actions refresh log](docs/screenshots/refresh_github_actions_log.jpg)

`data/refresh_log.csv` for that run:

```
run_utc,dataset,status,rows,latest_observation,detail
2026-11-29T23:39:04Z,fx,ok,4146,2026-11-27,no new data at source
2026-11-29T23:39:04Z,inflation,ok,202,2026-10-01,no new data at source
2026-11-29T23:39:04Z,rates,ok,202,2026-10-01,no new data at source
2026-11-29T23:39:04Z,us_rates,ok,203,2026-11-01,no new data at source
2026-11-29T23:39:04Z,reserves,ok,4146,2026-11-26,no new data at source
2026-11-29T23:39:04Z,oil_price,ok,3976,2026-11-26,no new data at source
2026-11-29T23:39:04Z,oil_production,ok,202,2026-10-01,no new data at source
2026-11-29T23:39:04Z,prices,ok,202,2026-08-01,no new data at source
2026-11-29T23:39:04Z,gdp,ok,22,2025-01-01,no new data at source
```

**In-app refresh on Streamlit Cloud.** Pressing **Fetch latest data now** on the live app moved *Last successful data
refresh* from 00:39 WAT to **00:43 WAT** with 9/9 datasets OK (header screenshot in 1.1). The per-dataset status table:

![Refresh status](docs/screenshots/dash_07_refresh_status.jpg)

**Failure handling, observed for real.** On the first GitHub Actions run, the U.S. rate (then taken from FRED) timed
out because FRED blocks GitHub's cloud servers. The pipeline kept the previous file, logged the failure, and still
refreshed the other datasets:

```
2026-11-29T23:33:03Z,rates,failed,0,2026-10-01,"ReadTimeout: HTTPSConnectionPool(host='fred.stlouisfed.org', ...)"
```

Fix: the U.S. 3-month rate now comes from the U.S. Treasury's own daily yield-curve file (the primary source), with
FRED as fallback, and it is a separate dataset so a U.S. outage can never block the CBN rates.

---

## 4. Issues found and fixed during development

| Issue | Fix |
|---|---|
| FRED times out from GitHub-hosted runners | Switched U.S. 3-month rate to U.S. Treasury (primary); FRED fallback; isolated dataset |
| IMF DataMapper API returns HTTP 403 to scripts | Used the IMF's official SDMX 3.0 API (same WEO data) instead |
| NBS CPI rebasing (Jan 2025) breaks the price level | Linked the series using NBS's published Jan-2025 y/y rate; verified against NBS inflation (diff 0.001 pp) |
| 2023 devaluation (≈225 % realized depreciation) squashes chart 4 | Default y-axis −40…100 % with the peak labelled; *Show full scale* toggle |
| Refresh reported "new data" when nothing changed (float round-off) | Change detection compares the saved CSV text |
| Event labels overlapped on charts | Staggered labels |

## 5. Limitations

- Release lags: CBN monthly series ~1 month; IMF CPI ~3 months (limits the RER chart to Aug 2026); WEO is semi-annual.
- The CBN T-bill figure is a monthly money-market average, and the U.S. rate is a bond-equivalent par yield; the
  parity chart is indicative, not a tradeable carry return.
- The official rate is the CBN's NFEM-based central rate; parallel-market rates are not included (no reliable primary
  source).
- Free Streamlit apps sleep after a few days without visitors; the data in the repository keep refreshing, and the app
  wakes in ~30 seconds.

## 6. Files

- Code and README: https://github.com/asinugobi/nigeria-macro-dashboard
- Refresh log: [`data/refresh_log.csv`](data/refresh_log.csv) · metadata: [`data/metadata.json`](data/metadata.json)
- Verification results: [`verification/verification_results.csv`](verification/verification_results.csv)
- Screenshots: [`docs/screenshots/`](docs/screenshots/)
- PDF of this write-up: `Nigeria Country Dashboard Submission.pdf` (rebuild with `python docs/tools/build_pdf.py`, then print `docs/writeup_print.html` to PDF)
