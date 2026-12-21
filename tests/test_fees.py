import pytest

from flip_agent.fees import FeeSchedule, build_fee_table, get_fee_schedule


def test_percent_plus_fixed():
    assert FeeSchedule("x", percent=0.10, fixed=0.50).fee_for(100) == 10.50


def test_min_fee_applies():
    assert FeeSchedule("x", percent=0.20, min_fee=2.95).fee_for(5) == 2.95


def test_zero_sale_has_no_fee():
    assert FeeSchedule("x", percent=0.10, fixed=0.50).fee_for(0) == 0.0


def test_overrides_merge_with_defaults():
    table = build_fee_table({"ebay": {"percent": 0.15}, "newsite": {"percent": 0.05}})
    assert table["ebay"].percent == 0.15
    assert table["ebay"].fixed == 0.40  # kept from default
    assert table["newsite"].fee_for(100) == 5.0


def test_unknown_platform_raises():
    with pytest.raises(ValueError):
        get_fee_schedule("nowhere")
