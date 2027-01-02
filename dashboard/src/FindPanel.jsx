import { useEffect, useState } from "react";
import { evaluateItems, getStatus, itemsFromCsv, scan, sourceFromUrl, titleFromUrl } from "./api";

const TARGETS_KEY = "flip-agent.targets";
// Small, cheap items: ship-out is a USPS Ground Advantage-sized parcel.
const DEFAULT_TARGETS = { ship_out: 4.5, min_profit: 5, min_roi: 0.5 };
const SUGGESTIONS = ["phone case", "LED strip lights", "silicone kitchen utensils", "hair claw clips", "car phone mount", "reusable water bottle"];
const TEMPLATE =
  "title,price,quantity,url,shipping_in\n" +
  '"Silicone Kitchen Utensil Set 12pcs",6.80,10,https://www.aliexpress.us/item/1005001.html,0\n';

function load(key, fallback) {
  try {
    return { ...fallback, ...JSON.parse(localStorage.getItem(key) || "{}") };
  } catch {
    return fallback;
  }
}

const field =
  "w-full min-w-0 rounded-xl border border-k8-border bg-k8-dark px-3 py-1.5 text-sm text-k8-white placeholder:text-k8-muted focus:border-k8-purple focus:outline-none";

function Label({ children, hint }) {
  return (
    <span className="mb-1 block text-xs uppercase tracking-wide text-k8-muted">
      {children}
      {hint && <span className="ml-1 normal-case tracking-normal text-k8-muted/80">{hint}</span>}
    </span>
  );
}

function Tab({ active, onClick, children }) {
  return (
    <button
      onClick={onClick}
      className={`border-b-2 px-1 pb-2 text-sm transition-colors ${
        active ? "border-k8-purple text-k8-white" : "border-transparent text-k8-mutedLight hover:text-k8-white"
      }`}
    >
      {children}
    </button>
  );
}

export default function FindPanel({ onResult, busy, setBusy }) {
  const [tab, setTab] = useState("search");
  const [status, setStatus] = useState(null);
  const [targets, setTargets] = useState(() => load(TARGETS_KEY, DEFAULT_TARGETS));
  const [search, setSearch] = useState(() => load("flip-agent.search", { q: "", max_price: 10, condition: "", sources: ["ebay", "aliexpress"] }));
  const [rows, setRows] = useState([{ url: "", title: "", price: "", quantity: 1 }]);
  const [csv, setCsv] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getStatus().then(setStatus).catch(() => setStatus({ offline: true }));
    // ?q=phone+case runs that search on load, so a search can be bookmarked.
    const q = new URLSearchParams(window.location.search).get("q");
    if (q) doSearch(q);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    try {
      localStorage.setItem(TARGETS_KEY, JSON.stringify(targets));
      localStorage.setItem("flip-agent.search", JSON.stringify(search));
    } catch {
      // storage blocked: settings last for this visit only
    }
  }, [targets, search]);

  const run = async (fn) => {
    setError("");
    setBusy(true);
    try {
      onResult(await fn());
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const doSearch = (q = search.q) => {
    if (!q.trim()) return setError("Type what you're looking for, or pick a suggestion.");
    setSearch((s) => ({ ...s, q }));
    try {
      history.replaceState(null, "", `?q=${encodeURIComponent(q)}`);
    } catch {
      // ignore: the URL just won't reflect the search
    }
    run(() => scan({ ...search, q, ...targets }));
  };

  const setRow = (i, patch) =>
    setRows((rs) =>
      rs.map((r, j) => {
        if (j !== i) return r;
        const next = { ...r, ...patch };
        if (patch.url !== undefined && !r.title) next.title = titleFromUrl(patch.url);
        return next;
      })
    );

  const priceRows = () => {
    const items = rows
      .filter((r) => r.title.trim() && Number(r.price) > 0)
      .map((r) => ({ ...r, price: Number(r.price), quantity: Number(r.quantity) || 1, source: sourceFromUrl(r.url) }));
    if (!items.length) return setError("Add at least one item with a title and a price.");
    run(() => evaluateItems(items, targets, "import"));
  };

  const readCsv = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setError("");
    try {
      const items = itemsFromCsv(await file.text());
      if (!items.length) throw new Error("No rows with both a title and a price were found.");
      setCsv({ name: file.name, items: items.slice(0, 60), total: items.length });
    } catch (err) {
      setCsv(null);
      setError(err.message);
    }
  };

  const keys = status?.sources || {};
  const noEbay = status && !status.offline && !keys.ebay;

  return (
    <section className="mb-6 rounded-2xl border border-k8-border bg-k8-card p-4">
      <div className="mb-4 flex flex-wrap gap-5 border-b border-k8-border">
        <Tab active={tab === "search"} onClick={() => setTab("search")}>Search marketplaces</Tab>
        <Tab active={tab === "links"} onClick={() => setTab("links")}>Add links</Tab>
        <Tab active={tab === "csv"} onClick={() => setTab("csv")}>Upload wholesale CSV</Tab>
      </div>

      {status?.offline && (
        <p className="mb-3 rounded-lg bg-k8-coral/10 px-3 py-2 text-xs text-k8-coral">
          The live API isn't running, so searching and pricing are unavailable. Locally, start it with{" "}
          <code>python dashboard/scripts/dev_api.py</code>.
        </p>
      )}
      {noEbay && (
        <p className="mb-3 rounded-lg bg-k8-amber/10 px-3 py-2 text-xs text-k8-amber">
          eBay keys aren't set, so nothing can be priced for resale yet. Add EBAY_CLIENT_ID and EBAY_CLIENT_SECRET in Vercel
          (see the README).
        </p>
      )}

      {tab === "search" && (
        <div>
          <div className="grid gap-3 md:grid-cols-[minmax(0,1fr)_120px_120px_auto] md:items-end">
            <label className="block">
              <Label>What to look for</Label>
              <input
                value={search.q}
                onChange={(e) => setSearch({ ...search, q: e.target.value })}
                onKeyDown={(e) => e.key === "Enter" && doSearch()}
                placeholder="e.g. phone case, LED lights, kids toys"
                className={field}
              />
            </label>
            <label className="block">
              <Label>Max per unit</Label>
              <div className="flex items-center rounded-xl border border-k8-border bg-k8-dark focus-within:border-k8-purple">
                <span className="pl-3 text-sm text-k8-muted">$</span>
                <input
                  type="number"
                  min="0"
                  value={search.max_price || ""}
                  placeholder="Any"
                  onChange={(e) => setSearch({ ...search, max_price: e.target.value })}
                  className="w-full min-w-0 bg-transparent px-2 py-1.5 text-sm text-k8-white focus:outline-none"
                />
              </div>
            </label>
            <label className="block">
              <Label>Condition</Label>
              <select value={search.condition} onChange={(e) => setSearch({ ...search, condition: e.target.value })} className={field}>
                <option value="">Any</option>
                <option value="new">New</option>
                <option value="used">Used</option>
              </select>
            </label>
            <button
              onClick={() => doSearch()}
              disabled={busy}
              className="rounded-xl bg-k8-purple px-5 py-1.5 text-sm font-semibold text-k8-dark hover:bg-k8-purpleLight disabled:opacity-50"
            >
              {busy ? "Searching…" : "Search"}
            </button>
          </div>

          <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2">
            <span className="text-xs uppercase tracking-wide text-k8-muted">Buy from</span>
            {[
              ["ebay", "eBay (cheapest Buy It Now)"],
              ["aliexpress", "AliExpress (wholesale)"],
            ].map(([id, label]) => (
              <label key={id} className="flex items-center gap-1.5 text-sm text-k8-mutedLight">
                <input
                  type="checkbox"
                  checked={search.sources.includes(id)}
                  onChange={(e) =>
                    setSearch({ ...search, sources: e.target.checked ? [...search.sources, id] : search.sources.filter((s) => s !== id) })
                  }
                  className="accent-k8-purple"
                />
                {label}
                {status && !status.offline && (
                  <span className={`text-[11px] ${keys[id] ? "text-k8-green" : "text-k8-coral"}`}>{keys[id] ? "● ready" : "● needs keys"}</span>
                )}
              </label>
            ))}
          </div>

          <div className="mt-3 flex flex-wrap gap-2">
            {SUGGESTIONS.map((s) => (
              <button
                key={s}
                onClick={() => doSearch(s)}
                disabled={busy}
                className="rounded-lg border border-k8-border px-2.5 py-1 text-xs text-k8-mutedLight hover:border-k8-purple hover:text-k8-white disabled:opacity-50"
              >
                {s}
              </button>
            ))}
          </div>
        </div>
      )}

      {tab === "links" && (
        <div>
          <p className="mb-3 text-xs text-k8-mutedLight">
            For Temu, Shein, Alibaba, DHgate, Walmart or any other site: paste the product link and the price you see there. These
            sites don't offer a price lookup, so check the price matches. Each item is priced against eBay resale listings.
          </p>
          <div className="space-y-2">
            {rows.map((r, i) => (
              <div key={i} className="grid grid-cols-2 gap-2 md:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)_100px_80px_auto]">
                <input value={r.url} onChange={(e) => setRow(i, { url: e.target.value })} placeholder="https://www.temu.com/…" className={`${field} col-span-2 md:col-span-1`} />
                <input value={r.title} onChange={(e) => setRow(i, { title: e.target.value })} placeholder="Product name" className={`${field} col-span-2 md:col-span-1`} />
                <input type="number" min="0" step="0.01" value={r.price} onChange={(e) => setRow(i, { price: e.target.value })} placeholder="Price $" className={field} />
                <input type="number" min="1" value={r.quantity} onChange={(e) => setRow(i, { quantity: e.target.value })} placeholder="Qty" title="Units you'd buy" className={field} />
                <button onClick={() => setRows(rows.filter((_, j) => j !== i))} disabled={rows.length === 1} className="text-xs text-k8-muted hover:text-k8-coral disabled:opacity-30">
                  Remove
                </button>
              </div>
            ))}
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            <button onClick={() => setRows([...rows, { url: "", title: "", price: "", quantity: 1 }])} className="rounded-xl border border-k8-border px-3 py-1.5 text-sm text-k8-mutedLight hover:border-k8-purple hover:text-k8-white">
              Add another
            </button>
            <button onClick={priceRows} disabled={busy} className="rounded-xl bg-k8-purple px-5 py-1.5 text-sm font-semibold text-k8-dark hover:bg-k8-purpleLight disabled:opacity-50">
              {busy ? "Pricing…" : "Price these items"}
            </button>
          </div>
        </div>
      )}

      {tab === "csv" && (
        <div>
          <p className="mb-3 text-xs text-k8-mutedLight">
            A supplier price list (Alibaba, DHgate, a liquidation manifest) with a title and unit price column; quantity/MOQ, link,
            image and per-unit shipping are optional. Up to 60 rows per run.{" "}
            <a href={`data:text/csv;charset=utf-8,${encodeURIComponent(TEMPLATE)}`} download="flip-agent-wholesale.csv" className="text-k8-purpleLight hover:text-k8-white">
              Download a template
            </a>
          </p>
          <div className="flex flex-wrap items-center gap-3">
            <label className="cursor-pointer rounded-xl border border-k8-border px-3 py-1.5 text-sm text-k8-mutedLight hover:border-k8-purple hover:text-k8-white">
              Choose CSV
              <input type="file" accept=".csv,text/csv" className="hidden" onChange={readCsv} />
            </label>
            {csv && (
              <>
                <span className="text-sm text-k8-mutedLight">
                  {csv.name}: {csv.total} item{csv.total === 1 ? "" : "s"}
                  {csv.total > csv.items.length ? ` (first ${csv.items.length} will be priced)` : ""}
                </span>
                <button onClick={() => run(() => evaluateItems(csv.items, targets, "wholesale"))} disabled={busy} className="rounded-xl bg-k8-purple px-5 py-1.5 text-sm font-semibold text-k8-dark hover:bg-k8-purpleLight disabled:opacity-50">
                  {busy ? "Pricing…" : `Price ${csv.items.length} items`}
                </button>
              </>
            )}
          </div>
          {csv && (
            <ul className="mt-3 space-y-0.5 text-xs text-k8-mutedLight">
              {csv.items.slice(0, 5).map((it, i) => (
                <li key={i} className="truncate">
                  {it.title} · ${it.price.toFixed(2)} × {it.quantity}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      <div className="mt-4 grid grid-cols-3 gap-3 border-t border-k8-border pt-3 sm:max-w-lg">
        <label className="block">
          <Label hint="per sale">Ship out</Label>
          <input type="number" min="0" step="0.5" value={targets.ship_out} onChange={(e) => setTargets({ ...targets, ship_out: e.target.value })} className={field} />
        </label>
        <label className="block">
          <Label hint="per unit">Min profit</Label>
          <input type="number" min="0" step="1" value={targets.min_profit} onChange={(e) => setTargets({ ...targets, min_profit: e.target.value })} className={field} />
        </label>
        <label className="block">
          <Label>Min ROI %</Label>
          <input
            type="number"
            min="0"
            step="5"
            value={Math.round(Number(targets.min_roi) * 100)}
            onChange={(e) => setTargets({ ...targets, min_roi: Number(e.target.value) / 100 })}
            className={field}
          />
        </label>
      </div>

      {error && <p className="mt-3 rounded-lg bg-k8-coral/10 px-3 py-2 text-sm text-k8-coral">{error}</p>}
    </section>
  );
}
