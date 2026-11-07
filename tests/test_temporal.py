from ledger.temporal import fmt_day, in_window, parse_date, resolve_when


def test_parse_longmemeval_format():
    assert parse_date("2023/05/20 (Sat) 02:21") == "2023-05-20T02:21"
    assert parse_date("2023-05-20") == "2023-05-20T00:00"


def test_resolve_offsets_and_weekdays():
    base = "2023-05-20T10:00"  # a Saturday
    assert resolve_when({"kind": "offset", "days": -14}, base) == "2023-05-06"
    assert resolve_when({"kind": "absolute", "date": "06-01"}, base) == "2023-06-01"
    assert resolve_when({"kind": "absolute", "date": "2022-12-31"}, base) == "2022-12-31"
    assert resolve_when({"kind": "weekday", "weekday": "friday", "direction": "last"}, base) == "2023-05-19"
    assert resolve_when({"kind": "weekday", "weekday": "monday", "direction": "next"}, base) == "2023-05-22"
    assert resolve_when({"kind": "none"}, base) is None
    assert resolve_when({"kind": "absolute", "date": "garbage"}, base) is None


def test_window_and_format():
    assert in_window("2023-05-20", "2023-05-01", "2023-05-31")
    assert not in_window("2023-07-20", "2023-05-01", "2023-05-31")
    assert fmt_day("2023-05-20T10:00") == "2023-05-20 (Sat)"
