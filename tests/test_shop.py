import json
import re

from flip_agent.cli import main
from flip_agent.config import Settings, load_settings
from flip_agent.shop import read_items, render_shop, shop_config


def embedded(html, tag):
    return json.loads(re.search(rf'<script id="{tag}"[^>]*>(.*?)</script>', html, re.S).group(1))


def test_shop_command_writes_page(tmp_path, capsys):
    out = tmp_path / "shop.html"
    assert main(["shop", "-o", str(out), "--budget", "250"]) == 0
    html = out.read_text(encoding="utf-8")
    assert embedded(html, "cfg")["budget"] == 250
    assert "sunset lamp" in embedded(html, "seed")
    assert "4 items" in capsys.readouterr().out


def test_fees_and_shop_settings_come_from_config(tmp_path):
    path = tmp_path / "c.toml"
    path.write_text("[shop]\nbudget = 60\n[fees.ebay]\npercent = 0.15\n[fees.fb_shipped]\npercent = 0.05\n")
    cfg = shop_config(load_settings(path))
    assert cfg["budget"] == 60
    assert cfg["platforms"]["ebay"]["pct"] == 0.15
    assert cfg["platforms"]["fb_shipped"]["pct"] == 0.05


def test_starter_items_have_matching_buy_and_sale_links():
    hosts = {s["id"]: s["host"] for s in shop_config(Settings())["sites"]["sell"]}
    for item in read_items():
        assert item["url"].startswith("https://") and item["checked"]
        assert f".{hosts[item['platform']]}." in item["sell_url"]
        assert float(item["sell_price"]) <= float(item["sell_url_price"])


def test_every_selling_site_has_fees_and_a_search_link():
    cfg = shop_config(Settings())
    assert {s["id"] for s in cfg["sites"]["sell"]} == set(cfg["platforms"])
    for site in cfg["sites"]["buy"] + cfg["sites"]["sell"]:
        assert site["url"].startswith("https://") and "{" in site["url"] and site["host"] in site["url"]


def test_blank_columns_get_defaults(tmp_path):
    path = tmp_path / "i.csv"
    path.write_text("Name,lot_price,units\nMugs,20,10\n")
    item = read_items(path)[0]
    assert (item["platform"], item["sell_through"], item["sell_price"]) == ("ebay", "0.5", "")


def test_bad_csv_is_reported(tmp_path, capsys):
    path = tmp_path / "i.csv"
    path.write_text("name,units\nMugs,10\n")
    assert main(["shop", "--items", str(path), "-o", str(tmp_path / "x.html")]) == 1
    assert "lot_price" in capsys.readouterr().err
    path.write_text("name,lot_price,units\nMugs,cheap,10\n")
    assert main(["shop", "--items", str(path), "-o", str(tmp_path / "x.html")]) == 1


def test_item_text_cannot_break_out_of_the_page():
    item = {**read_items()[0], "name": "</script><script>alert(1)</script>__ITEMS__"}
    html = render_shop([item], shop_config(Settings()))
    assert "<script>alert" not in html
    assert item["name"] in embedded(html, "seed")
