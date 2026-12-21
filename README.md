# flip-agent

A Python command-line agent for resale flipping. It finds underpriced items, estimates what they'll sell for from recent sold comps, works out profit after platform fees and shipping, and tracks your inventory from purchase to sale.

```
$ flip-agent scan -n 4
DECISION  SCORE  ITEM                                        COST     RESALE   PROFIT   ROI   CONF
--------  -----  ------------------------------------------  -------  -------  -------  ----  ----
BUY       100    LEGO Star Wars Millennium Falcon 75192 sea  $215.00  $726.20  $404.58  188%  high
BUY       52     Patagonia Nano Puff Jacket Mens M           $35.00   $89.30   $32.07   92%   high
BUY       50     Vitamix 5200 Blender                        $75.00   $169.84  $61.94   83%   high
BUY       47     Arcteryx Beta AR Shell Jacket               $165.00  $330.26  $111.10  67%   high
```

It runs right away on bundled sample data, needs no third-party packages, and is built so real marketplace data can be plugged in later.

## Quick start

Requires Python 3.11+.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"

flip-agent scan                       # rank every sample listing
flip-agent evaluate "Sony WH-1000XM4 headphones" 60 --category electronics
flip-agent fees 100                   # compare platform fees at a $100 sale
pytest                                # run the tests
```

You can also run it without installing: `python -m flip_agent scan` from inside `src/`.

## How it decides

1. **Match comps.** Sold items are matched to a listing by an exact `match_key` (such as a model number) when one exists, or otherwise by title similarity. Comps older than 90 days are dropped, and same-condition comps are preferred.
2. **Estimate resale.** Takes the median sold price after trimming outliers, with a 25th–75th percentile range. Confidence is high, medium or low depending on comp count and spread.
3. **Profit math.** Profit = resale − platform fee − outbound shipping − (price + inbound shipping).
4. **Decide.**
   - **BUY** when profit and ROI both clear your targets (by default $20 and 30%).
   - **WATCH** when the item is profitable but below target, or when there are too few comps to trust the estimate.
   - **PASS** otherwise.
5. **Score (0–100).** Mostly ROI, plus a small bonus for dollar profit, weighted by confidence.

`evaluate` also prints **Max to pay**: the highest price that still hits both targets, which is useful when negotiating.

## Commands

| Command | What it does |
|---|---|
| `scan [-q text] [-c category] [--only buy\|watch\|pass] [-n N]` | Evaluate and rank every listing from a source |
| `evaluate TITLE PRICE [--category] [--condition] [--shipping-in] [--match-key]` | Check one item you found |
| `fees PRICE` | Compare what each platform takes |
| `inv add TITLE COST [--category] [--source] [--date]` | Record a purchase |
| `inv list [--status bought\|listed\|sold]` | Show inventory |
| `inv list-item ID PRICE [--platform]` | Mark an item listed |
| `inv sell ID PRICE [--fees] [--shipping] [--platform]` | Mark an item sold (fees are calculated if omitted) |
| `inv report [--json]` | Revenue, profit, ROI, capital tied up, average days to sell |

Global options: `--config path.toml`. Source options: `--source sample|csv|ebay`, `--platform`, `--json`.

## Data sources

| Source | Status | Use |
|---|---|---|
| `sample` | Ready | Bundled demo listings and comps (`src/flip_agent/data/`) |
| `csv` | Ready | `--source csv --listings mine.csv --comps sold.csv` |
| `ebay` | Stub | Needs your own eBay developer keys; see `src/flip_agent/sources/ebay.py` |

**CSV columns.** Listings: `id,title,price` are required; `category,source,condition,shipping_in,url,location,match_key,image_url` are optional. Comps: `title,sold_price` are required; `condition,platform,days_ago,match_key` are optional.

To add a source, subclass `Source` in `src/flip_agent/sources/`, implement `listings()` and `comps()`, and register it in `SOURCES`.

## Configuration

Copy `config.example.toml` to `flip-agent.toml` (git-ignored) to set profit targets, per-category shipping costs, and fee rates. **The built-in fee rates are approximate.** Marketplaces change fees often and by category, so check current rates before relying on the numbers.

## Dashboard

`dashboard/` is a React (Vite + Tailwind) dashboard for the scan results. It shows the suggested buys with capital needed and projected profit. Each item links to the listing (or a search for it on the marketplace it came from), to recent sold comps, and to the sell page, and its details show the profit math and every matched comp. You can switch the selling platform (eBay, Mercari, Poshmark, FB Marketplace) to compare fees.

```bash
python dashboard/scripts/export_data.py   # refresh dashboard/public/data/scan.json
cd dashboard
npm install
npm run dev                               # http://localhost:5173
```

**Budget.** Set a starting budget, a total spend cap for this round, a per-item cap, and an optional item limit. The dashboard fills that budget with suggested buys in score order, tags each one "In budget" or why it was skipped, and shows the cash left over, projected profit, and your budget after everything sells. The settings are saved in your browser.

**Where to buy and sell.** Every item lists places to buy it: the listing itself, then searches on eBay (Buy It Now, cheapest first), FB Marketplace, OfferUp, Craigslist, Mercari and ShopGoodwill. It also lists the profit from selling on each platform, with the best one marked. "Best per item" evaluates each item on its most profitable platform. FB Marketplace is local pickup with no fees or shipping, so it usually wins on paper.

**Photos.** A listing's `image_url` is used when it has one. Otherwise the export script looks for a freely licensed photo by title on Openverse and Wikimedia Commons (commercial-use licenses only), and the dashboard marks it Stock and credits it. A photo is only used when its name matches the item's key words and model numbers, so some items show a category icon instead. Results are cached in `dashboard/scripts/image_cache.json`; pass `--refresh-images` to search again or `--no-images` to skip it.

The export script takes the same `--source csv --listings ... --comps ...` and `--config` options as `scan`. Use **Open scan file** in the dashboard to view any export without rebuilding. To deploy on Vercel, set the project's root directory to `dashboard`.

## Project layout

```
src/flip_agent/
  agent.py        evaluation engine (BUY/WATCH/PASS, score, max buy price)
  pricing.py      comp matching and resale estimate
  fees.py         platform fee schedules
  inventory.py    SQLite inventory and reporting
  config.py       TOML settings
  cli.py          command-line interface
  sources/        sample, csv, ebay (stub)
  data/           sample listings and comps
tests/            pytest suite
```

## Roadmap

- Live eBay listings and sold comps
- Facebook Marketplace / OfferUp listing import
- Saved searches with alerts for new BUYs
- Sell-through rate (sold ÷ listed) as a demand signal in the score
