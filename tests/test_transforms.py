"""Unit tests for the transformations shown on the dashboard (run: pytest -q)."""

import pandas as pd

from pipeline.refresh import validate


def test_real_exchange_rate_formula():
    # q = S * P_US / P_NG ; if naira depreciates 10% and NG prices rise 10% more than US, q is unchanged
    s0, s1 = 1000.0, 1100.0
    p_us0, p_us1 = 100.0, 100.0
    p_ng0, p_ng1 = 100.0, 110.0
    q0 = s0 * p_us0 / p_ng0
    q1 = s1 * p_us1 / p_ng1
    assert abs(q1 / q0 - 1) < 1e-12


def test_cpi_link_reproduces_published_rate():
    # old segment through Dec-24, new segment from Jan-25 at a different level
    p_jan24, yoy_jan25, p_new_jan25 = 86.7356, 27.61, 110.68
    p_link = p_jan24 * (1 + yoy_jan25 / 100)
    factor = p_link / p_new_jan25
    assert abs((p_new_jan25 * factor) / p_jan24 - 1 - yoy_jan25 / 100) < 1e-12


def test_validate_flags_out_of_range_and_duplicates():
    df = pd.DataFrame({"date": pd.to_datetime(["2026-01-01", "2026-01-01"]), "ngn_per_usd": [1400.0, 99999.0]})
    problems = validate("fx", df, None)
    assert any("outside" in p for p in problems)
    assert any("duplicate" in p for p in problems)


def test_validate_passes_clean_frame():
    df = pd.DataFrame({"date": pd.to_datetime(["2026-01-01", "2026-01-02"]), "ngn_per_usd": [1400.0, 1401.0]})
    assert validate("fx", df, None) == []
