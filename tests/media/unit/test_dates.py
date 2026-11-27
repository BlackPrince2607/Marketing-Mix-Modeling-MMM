from media.transforms.dates import parse_event_date


def test_iso():
    r = parse_event_date("2024-01-10")
    assert r.event_date.isoformat() == "2024-01-10"
    assert r.status == "clean"


def test_mdy_unambiguous():
    r = parse_event_date("07/21/2023")
    assert r.event_date.isoformat() == "2023-07-21"
    assert r.status == "recoverable_mdy"


def test_dmy_unambiguous():
    r = parse_event_date("29/10/2023")
    assert r.event_date.isoformat() == "2023-10-29"
    assert r.status == "recoverable_dmy"


def test_ambiguous_quarantine():
    r = parse_event_date("07/03/2023")
    assert r.event_date is None
    assert r.status == "ambiguous"
    assert r.rule_code == "DATE_AMBIGUOUS_SLASH"
    assert r.mdy_candidate is not None
    assert r.dmy_candidate is not None


def test_invalid():
    r = parse_event_date("32/13/2024")
    assert r.event_date is None
    assert r.status == "unparseable"


def test_month_name():
    r = parse_event_date("Jul 15, 2024")
    assert r.event_date.isoformat() == "2024-07-15"
    r2 = parse_event_date("15-Mar-2024")
    assert r2.event_date.isoformat() == "2024-03-15"
