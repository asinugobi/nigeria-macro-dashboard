"""Refresh every dataset, validate it, and record the result.

Run:  python -m pipeline.refresh

Writes
  data/<name>.csv         one tidy file per dataset (only replaced if the new pull passes checks)
  data/metadata.json      per-dataset source, units, latest observation, last successful refresh
  data/refresh_log.csv    one row per dataset per run (append-only audit trail)

A dataset that fails to download or fails validation keeps its previous CSV, and
its "last_success_utc" is left unchanged, so the dashboard always shows when each
series was last refreshed successfully. Exit code is 0 if at least one dataset
refreshed; 1 if all failed.
"""

from __future__ import annotations

import json
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from pipeline.catalog import CATALOG
from pipeline.sources import FETCHERS, fetch_inflation, fetch_prices

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
META = DATA / "metadata.json"
LOG = DATA / "refresh_log.csv"


def validate(name: str, df: pd.DataFrame, old: pd.DataFrame | None) -> list[str]:
    """Return a list of problems (empty list = OK)."""
    cfg = CATALOG[name]
    col = cfg["key_col"]
    problems = []
    if df.empty:
        return ["no rows returned"]
    if col not in df:
        return [f"missing column {col}"]
    s = df[col].dropna()
    if s.empty:
        problems.append(f"{col} is empty")
    lo, hi = cfg["valid_range"]
    bad = s[(s < lo) | (s > hi)]
    if len(bad):
        problems.append(f"{len(bad)} values of {col} outside [{lo}, {hi}]")
    if df["date"].duplicated().any():
        problems.append("duplicate dates")
    if old is not None and len(df) < 0.9 * len(old):
        problems.append(f"row count fell from {len(old)} to {len(df)}")
    return problems


def latest_obs(name: str, df: pd.DataFrame) -> str:
    col = CATALOG[name]["key_col"]
    d = df.dropna(subset=[col])
    if name == "gdp":
        d = d[~d["is_projection"]]
    return pd.Timestamp(d["date"].max()).strftime("%Y-%m-%d")


def main() -> int:
    DATA.mkdir(exist_ok=True)
    meta = json.loads(META.read_text()) if META.exists() else {}
    run_ts = datetime.now(timezone.utc).replace(microsecond=0)
    run_iso = run_ts.isoformat().replace("+00:00", "Z")
    log_rows = []
    ok_count = 0
    infl_cache = None

    for name in FETCHERS:
        path = DATA / f"{name}.csv"
        old = pd.read_csv(path, parse_dates=["date"]) if path.exists() else None
        entry = meta.get(name, {})
        status, detail, rows, latest = "failed", "", 0, entry.get("latest_observation", "")
        try:
            if name == "prices":
                df = fetch_prices(infl_cache)
            else:
                df = FETCHERS[name]()
            if name == "inflation":
                infl_cache = df
            problems = validate(name, df, old)
            if problems:
                detail = "; ".join(problems)
            else:
                new_text = df.to_csv(index=False, date_format="%Y-%m-%d", float_format="%.6f")
                changed = not path.exists() or path.read_text() != new_text
                path.write_text(new_text)
                status, rows, latest = "ok", len(df), latest_obs(name, df)
                detail = "new data" if changed else "no new data at source"
                entry["last_success_utc"] = run_iso
                entry["latest_observation"] = latest
                entry["rows"] = rows
                if name == "prices":
                    entry["cpi_link_factor"] = round(float(df["link_factor"].iloc[0]), 6)
                ok_count += 1
        except Exception as exc:  # network errors, schema changes, ...
            detail = f"{type(exc).__name__}: {exc}"[:300]
            traceback.print_exc()

        entry.update({k: v for k, v in CATALOG[name].items() if k != "valid_range"})
        entry["last_attempt_utc"] = run_iso
        entry["last_status"] = status
        entry["last_detail"] = detail
        meta[name] = entry
        log_rows.append(
            {"run_utc": run_iso, "dataset": name, "status": status, "rows": rows,
             "latest_observation": latest, "detail": detail}
        )
        print(f"{name:15s} {status:6s} rows={rows:<5} latest={latest:10s} {detail}")

    meta["_run"] = {
        "last_run_utc": run_iso,
        "last_full_success_utc": run_iso if ok_count == len(FETCHERS)
        else meta.get("_run", {}).get("last_full_success_utc", ""),
        "datasets_ok": ok_count,
        "datasets_total": len(FETCHERS),
    }
    META.write_text(json.dumps(meta, indent=2, default=str))
    log = pd.DataFrame(log_rows)
    log.to_csv(LOG, mode="a", header=not LOG.exists(), index=False)
    return 0 if ok_count else 1


if __name__ == "__main__":
    sys.exit(main())
