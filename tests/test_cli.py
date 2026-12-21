import json

from flip_agent.cli import main


def test_scan_sample(capsys):
    assert main(["scan"]) == 0
    out = capsys.readouterr().out
    assert "BUY" in out and "listings" in out


def test_scan_json_only_buys(capsys):
    assert main(["scan", "--json", "--only", "buy"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data and all(d["decision"] == "BUY" for d in data)


def test_evaluate(capsys):
    assert main(["evaluate", "Vitamix 5200 Blender", "60", "--category", "home"]) == 0
    assert "Max to pay" in capsys.readouterr().out


def test_csv_source(tmp_path, capsys):
    listings = tmp_path / "l.csv"
    comps = tmp_path / "c.csv"
    listings.write_text("id,title,price\n1,Garmin Forerunner 245,40\n")
    comps.write_text("title,sold_price\n" + "".join(f"Garmin Forerunner 245 watch,{p}\n" for p in (110, 115, 120)))
    assert main(["scan", "--source", "csv", "--listings", str(listings), "--comps", str(comps), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data[0]["estimate"]["comp_count"] == 3


def test_inventory_commands(tmp_path, capsys):
    db = str(tmp_path / "inv.db")
    assert main(["inv", "--db", db, "add", "Dyson V8", "70", "--category", "home"]) == 0
    assert main(["inv", "--db", db, "sell", "1", "160", "--shipping", "15"]) == 0
    capsys.readouterr()  # discard add/sell output
    assert main(["inv", "--db", db, "report", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["items_sold"] == 1 and report["profit"] > 0


def test_ebay_without_keys_errors(monkeypatch, capsys):
    monkeypatch.delenv("EBAY_CLIENT_ID", raising=False)
    monkeypatch.delenv("EBAY_CLIENT_SECRET", raising=False)
    assert main(["scan", "--source", "ebay"]) == 1
    assert "EBAY_CLIENT_ID" in capsys.readouterr().err


def test_config_file(tmp_path, monkeypatch, capsys):
    cfg = tmp_path / "flip-agent.toml"
    cfg.write_text('[agent]\nmin_roi = 5.0\n')
    assert main(["--config", str(cfg), "scan", "--json", "--only", "buy"]) == 0
    assert json.loads(capsys.readouterr().out) == []
