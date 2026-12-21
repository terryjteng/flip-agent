import pytest

from flip_agent.inventory import Inventory


@pytest.fixture
def inv(tmp_path):
    with Inventory(tmp_path / "test.db") as i:
        yield i


def test_full_lifecycle(inv):
    item = inv.add("Vitamix 5200", 60, category="home", bought_on="2026-01-01")
    assert item.status == "bought"
    inv.mark_listed(item.id, 189.99, "ebay", listed_on="2026-01-02")
    sold = inv.mark_sold(item.id, 180, fees=24.25, shipping_out=12, sold_on="2026-01-11")
    assert sold.status == "sold"
    assert sold.profit == 83.75
    assert sold.days_held == 10


def test_cannot_sell_twice(inv):
    item = inv.add("x", 10)
    inv.mark_sold(item.id, 20)
    with pytest.raises(ValueError):
        inv.mark_sold(item.id, 25)


def test_report(inv):
    a = inv.add("a", 50, bought_on="2026-01-01")
    inv.add("b", 30)
    inv.mark_sold(a.id, 100, fees=10, sold_on="2026-01-05")
    r = inv.report()
    assert r["items_sold"] == 1 and r["items_in_stock"] == 1
    assert r["capital_in_stock"] == 30
    assert r["profit"] == 40
    assert r["roi_on_sold"] == 0.8
    assert r["avg_days_to_sell"] == 4


def test_filter_and_delete(inv):
    a = inv.add("a", 1)
    inv.add("b", 2)
    inv.mark_listed(a.id, 5, "ebay")
    assert [i.title for i in inv.list("listed")] == ["a"]
    inv.delete(a.id)
    with pytest.raises(KeyError):
        inv.get(a.id)
