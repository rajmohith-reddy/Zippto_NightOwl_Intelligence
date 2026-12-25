"""IST night/day and launch boundary tests."""

import pandas as pd

from src.cleaning.pipeline import (
    classify_night_flag,
    classify_since_launch,
    normalize_city_names,
    parse_timestamps_to_ist,
)


def test_ist_night_day_boundaries():
    raw_ts = pd.Series([
        "2026-10-01 23:59:59",  # Day
        "2026-10-02 00:00:00",  # Night (inclusive start)
        "2026-10-02 03:59:59",  # Night (last second)
        "2026-10-02 04:00:00",  # Day (exclusive end)
    ])
    ts_ist, is_utc = parse_timestamps_to_ist(raw_ts)
    is_night = classify_night_flag(ts_ist).tolist()

    assert is_utc.tolist() == [False, False, False, False]
    assert is_night == [False, True, True, False]


def test_ist_launch_boundaries():
    raw_ts = pd.Series([
        "2026-09-27 23:59:59",  # Before launch
        "2026-09-28 00:00:00",  # Since launch (inclusive)
        "2026-09-28 00:00:01",  # Since launch
    ])
    ts_ist, _ = parse_timestamps_to_ist(raw_ts)
    since = classify_since_launch(ts_ist).tolist()
    assert since == [False, True, True]


def test_utc_to_ist_boundary_conversion():
    # IST = UTC + 05:30
    raw_ts = pd.Series([
        "2026-09-27T18:29:59Z",  # 2026-09-27 23:59:59 IST -> Day & Before launch
        "2026-09-27T18:30:00Z",  # 2026-09-28 00:00:00 IST -> Night & Since launch
        "2026-09-27T22:29:59Z",  # 2026-09-28 03:59:59 IST -> Night & Since launch
        "2026-09-27T22:30:00Z",  # 2026-09-28 04:00:00 IST -> Day & Since launch
    ])
    ts_ist, is_utc = parse_timestamps_to_ist(raw_ts)
    assert is_utc.tolist() == [True, True, True, True]
    assert classify_night_flag(ts_ist).tolist() == [False, True, True, False]
    assert classify_since_launch(ts_ist).tolist() == [False, True, True, True]


def test_city_normalization():
    raw_cities = pd.Series([
        "Bengaluru", "bengaluru", "Bangalore", "BLR", " blr ",
        "Mumbai", "mumbai", "Bombay",
        "Gurugram", "gurugram", "Gurgaon",
        "Hyderabad", "hyderabad", "Hyd",
    ])
    expected = [
        "Bengaluru", "Bengaluru", "Bengaluru", "Bengaluru", "Bengaluru",
        "Mumbai", "Mumbai", "Mumbai",
        "Gurugram", "Gurugram", "Gurugram",
        "Hyderabad", "Hyderabad", "Hyderabad",
    ]
    assert normalize_city_names(raw_cities).tolist() == expected
