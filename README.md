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

It searches real listings on eBay and AliExpress, prices anything you paste in from Temu or a wholesale price list, and needs no third-party Python packages. The table above is from the bundled **demo data**, which is made up and runs without any keys.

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
2. **Estimate resale.** Takes the median sold price after trimming outliers, with a 25th–75th percentile range. Confidence is high, medium or low depending on comp count and spread. When only asking prices of current listings are available (eBay without sold-data access), it uses the 25th percentile instead of the median and drops confidence a level, because asking prices run above sale prices and a quick sale means undercutting.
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
| `scan [-q text] [--max-price N] [-c category] [--only buy\|watch\|pass] [-n N]` | Evaluate and rank every listing from a source (with `--source ebay` or `aliexpress`, `-q` is the live search) |
| `evaluate TITLE PRICE [--category] [--condition] [--shipping-in] [--match-key]` | Check one item you found |
| `fees PRICE` | Compare what each platform takes |
| `shop [--items file.csv] [--budget N] [-o file.html] [--open]` | Build the Flip shop page for planning bulk buys |
| `inv add TITLE COST [--category] [--source] [--date]` | Record a purchase |
| `inv list [--status bought\|listed\|sold]` | Show inventory |
| `inv list-item ID PRICE [--platform]` | Mark an item listed |
| `inv sell ID PRICE [--fees] [--shipping] [--platform]` | Mark an item sold (fees are calculated if omitted) |
| `inv report [--json]` | Revenue, profit, ROI, capital tied up, average days to sell |

Global options: `--config path.toml`. Source options: `--source sample|csv|ebay|aliexpress`, `--platform`, `--json`.

## Data sources

| Source | Status | Use |
|---|---|---|
| `sample` | Ready | Bundled demo listings and comps (`src/flip_agent/data/`) |
| `csv` | Ready | `--source csv --listings mine.csv --comps sold.csv` |
| `ebay` | Live, needs keys | Cheapest Buy It Now listings (exact price, shipping, photo, direct link), and resale prices for everything |
| `aliexpress` | Live, needs keys | Wholesale products from the Affiliate API (price, photo, direct link, order count) |
| Temu / any link | Dashboard | Temu has no public API and forbids scraping, so paste links and prices in the dashboard |
| Wholesale CSV | Dashboard | Upload a supplier price list (title, unit price, optional quantity/MOQ, link, image, shipping) |

### Getting keys

**eBay** (required for resale prices). Create a free account at [developer.ebay.com](https://developer.ebay.com), open *Application Keys*, and create a **Production** keyset. Set `EBAY_CLIENT_ID` (App ID) and `EBAY_CLIENT_SECRET` (Cert ID). The free tier allows 5,000 calls a day; each item priced uses one search. Sold prices come from the Marketplace Insights API, which eBay grants only on request. Without it, resale estimates use asking prices as described above, and the dashboard says so.

**AliExpress.** Join [AliExpress Portals](https://portals.aliexpress.com) (the affiliate program), then create an app for the Affiliate API on the [Open Platform](https://openservice.aliexpress.com). Approval can take a few days. Set `ALIEXPRESS_APP_KEY`, `ALIEXPRESS_APP_SECRET` and `ALIEXPRESS_TRACKING_ID` (Portals → Account → Tracking ID; without it the API returns nothing). Optional: `ALIEXPRESS_SHIPPING`, the per-unit shipping to assume (default 0, since the API doesn't return shipping).

Locally, put them in a `.env` file in the repo root (git-ignored). On Vercel, add them under Project → Settings → Environment Variables and redeploy.

**Not yet verified against the live APIs.** The eBay and AliExpress clients are built from their published docs and tested against recorded-style responses, but no real call has been made yet. AliExpress signing tries HMAC-SHA256 first and falls back to MD5 if the gateway rejects it. After adding keys, run `flip-agent scan --source ebay -q "phone case" --max-price 10` and the same with `aliexpress` to confirm.

**CSV columns.** Listings: `id,title,price` are required; `category,source,condition,shipping_in,url,location,match_key,image_url` are optional. Comps: `title,sold_price` are required; `condition,platform,days_ago,match_key` are optional.

To add a source, subclass `Source` in `src/flip_agent/sources/`, implement `listings()` and `comps()`, and register it in `SOURCES`.

## Configuration

Copy `config.example.toml` to `flip-agent.toml` (git-ignored) to set profit targets, per-category shipping costs, and fee rates. **The built-in fee rates are US rates for most categories, checked January 2027.** Marketplaces change fees often and by category, so check current rates before relying on the numbers.

## Flip shop

`flip-agent shop --open` builds `flip-shop.html`, a single page for planning bulk buys. It needs no keys or server. Each pack shows cost, fees, postage and profit per unit, with a cart that tracks your budget and makes a shopping list. Counterfeit, recalled and similar risky items are blocked.

Every item has two links: the product page at the purchase price, and a sale on the selling site that supports the selling price. Items missing either one are never suggested, and changing a price or selling site drops the old sale link until you add one that matches. **Compare sites** searches Temu, Shein, Alibaba, AliExpress, DHgate, Walmart and more (the list is `src/flip_agent/data/sites.json`). Most of those sites have no price API, so open the links to confirm prices before buying.

Without `--items` it uses a few real starter listings checked on January 1, 2027. To use your own, save them as `candidates.csv` (git-ignored) and run `flip-agent shop --items candidates.csv --open`. Required columns: `name,lot_price,units`. Optional: `source,inbound_shipping,weight_oz,sell_price,sell_through,platform,risk,url,sell_url,sell_url_price,buyer_shipping,checked,note,image,product_id,orders,rating`. `platform` is `ebay`, `mercari`, `poshmark`, `depop`, `whatnot`, `tiktok`, `amazon`, `fb_local`, `fb_shipped` or `offerup`. Leave `sell_price` empty to type it on the page.

On the Vercel site the same page is at `/shop`, behind the password. Paste your own items there with **Load your own items**; they stay in your browser.

Fees come from `[fees.*]` and the other assumptions from `[shop]` in `flip-agent.toml`.

## Dashboard

`dashboard/` is a React (Vite + Tailwind) dashboard, and `api/` holds the Python functions behind it (`src/flip_agent/web.py`). It is deployed on Vercel behind a password.

- **Find items.** Search eBay and AliExpress live with a maximum price per unit, paste Temu (or any) links with the price you see, or upload a wholesale CSV. Every item is priced against eBay resale data for the same thing. Your targets (ship-out cost per sale, minimum profit per unit, minimum ROI) default to $4.50, $5 and 50% for small, cheap items, and are saved in your browser.
- **Direct links.** The Buy button opens the exact listing at the price shown. Compare links search Temu, AliExpress, eBay and other marketplaces for the same item. Each comparable eBay listing in an item's details links to that listing.
- **Budget.** Set a starting budget, a total spend cap, a per-unit cap and an optional item limit. The **In budget** view shows only the buys that fit, filled in score order (whole lots for bulk items), and it updates as you change the budget, category or filter. It also shows cash left, projected profit and your budget after everything sells.
- **Where to sell.** Profit from selling on eBay, Mercari, Poshmark and FB Marketplace, with the best marked. FB Marketplace is local pickup with no fees or shipping, so it usually wins on paper.
- **Bookmarks.** `?q=phone+case` runs that search on load, and `#<listing id>` opens an item's details.

Run it locally:

```bash
python dashboard/scripts/dev_api.py      # API on :8787, reads keys from .env
cd dashboard && npm install && npm run dev   # http://localhost:5173 (proxies /api)
```

**Deploying.** The Vercel project's root is the repo root: `vercel.json` builds `dashboard/` and serves `api/*.py` as Python functions, and `middleware.ts` asks for the `FLIP_PASSWORD` environment variable's password before anything loads (the site returns 503 if it isn't set). Deploy with `vercel deploy --prod` from the repo root.

**Demo data.** Until you search, the dashboard shows `dashboard/public/data/scan.json`, made from the bundled sample data by `python dashboard/scripts/export_data.py` (also `--source csv`). Demo items have no real listings, so the export looks up freely licensed stock photos (Openverse and Wikimedia Commons, credited in the item details; cached in `dashboard/scripts/image_cache.json`).

## Project layout

```
src/flip_agent/
  agent.py        evaluation engine (BUY/WATCH/PASS, score, max buy price)
  pricing.py      comp matching and resale estimate
  fees.py         platform fee schedules
  inventory.py    SQLite inventory and reporting
  config.py       TOML settings
  cli.py          command-line interface
  shop.py         Flip shop page builder
  live.py         live scans: find listings, price each on eBay
  report.py       evaluate on every platform, build the dashboard JSON
  web.py          the dashboard's JSON API
  sources/        sample, csv, ebay, aliexpress
  data/           sample listings and comps
api/              Vercel Python functions (thin wrappers around web.py)
dashboard/        React dashboard and scripts
middleware.ts     password gate on Vercel
tests/            pytest suite
```

## Roadmap

- Facebook Marketplace / OfferUp listing import
- Saved searches with alerts for new BUYs
- Sell-through rate (sold ÷ listed) as a demand signal in the score
