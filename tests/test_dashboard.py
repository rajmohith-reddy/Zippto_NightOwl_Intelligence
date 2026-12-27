from src.analytics.queries import get_connection
from src.dashboard.explorer import build_where, slice_metrics


def _metrics(band):
    where, params = build_where("All", band, (9, 16), "All")
    with get_connection() as con:
        return slice_metrics(con, where, params).iloc[0]


def test_night_slice_matches_official_answers():
    m = _metrics("00–03 Night")
    assert int(m.orders) == 29343
    assert round(m.aov, 2) == 475.08
    assert round(m.margin_per_order, 2) == -21.52
    assert round(m.repeat_rate_pct, 2) == 85.72
    assert round(m.on_time_pct, 2) == 80.31
