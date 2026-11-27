from decimal import Decimal

from media.transforms.currency import normalize_currency
from media.transforms.money import parse_money


def test_money_formats():
    assert parse_money("$1,249.50").value == Decimal("1249.50")
    assert parse_money("CAD 880.00").value == Decimal("880.00")
    assert parse_money("abc").status == "unparseable"
    assert parse_money(None).status == "missing"
    assert parse_money(-250).value == Decimal("-250.00")


def test_currency_no_default():
    assert normalize_currency("cad") == ("CAD", "recoverable")
    assert normalize_currency(None) == (None, "missing")
