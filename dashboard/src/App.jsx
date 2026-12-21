import { useEffect, useMemo, useRef, useState } from "react";
import { listingLink, sellLink, soldLink, sourceLabel } from "./links";

// ─────────────────────────────────────────────────────────────────────────────
// FORMATTING
// ─────────────────────────────────────────────────────────────────────────────
const money = (x) =>
  x == null ? "–" : `${x < 0 ? "-" : ""}$${Math.abs(x).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const money0 = (x) => `${x < 0 ? "-" : ""}$${Math.abs(Math.round(x)).toLocaleString("en-US")}`;
const pct = (x) => `${Math.round(x * 100)}%`;

const PLATFORMS = [
  { id: "ebay", label: "eBay" },
  { id: "mercari", label: "Mercari" },
  { id: "poshmark", label: "Poshmark" },
  { id: "facebook", label: "FB Marketplace" },
];

const DECISIONS = [
  { id: "BUY", label: "Suggested buys" },
  { id: "WATCH", label: "Watch" },
  { id: "PASS", label: "Pass" },
  { id: "ALL", label: "All" },
];

const DECISION_STYLE = {
  BUY: "bg-k8-green/15 text-k8-green border-k8-green/40",
  WATCH: "bg-k8-amber/15 text-k8-amber border-k8-amber/40",
  PASS: "bg-k8-surface text-k8-muted border-k8-border",
};

const CONF_STYLE = {
  high: "text-k8-green",
  medium: "text-k8-amber",
  low: "text-k8-coral",
  none: "text-k8-muted",
};

const SORTS = {
  score: (a, b) => b.score - a.score,
  profit: (a, b) => b.profit - a.profit,
  roi: (a, b) => b.roi - a.roi,
  cost: (a, b) => a.listing.price - b.listing.price,
};

// ─────────────────────────────────────────────────────────────────────────────
// PIECES
// ─────────────────────────────────────────────────────────────────────────────
function Stat({ label, value, sub, accent }) {
  return (
    <div className="rounded-2xl border border-k8-border bg-k8-card p-4">
      <div className="text-xs uppercase tracking-wide text-k8-muted">{label}</div>
      <div className={`mt-1 text-2xl font-semibold tabular-nums ${accent || "text-k8-white"}`}>{value}</div>
      {sub && <div className="mt-0.5 text-xs text-k8-mutedLight">{sub}</div>}
    </div>
  );
}

function Pill({ active, onClick, children, count }) {
  return (
    <button
      onClick={onClick}
      className={`whitespace-nowrap rounded-xl border px-3 py-1.5 text-sm transition-colors ${
        active
          ? "border-k8-purple bg-k8-purple/20 text-k8-white"
          : "border-k8-border text-k8-mutedLight hover:border-k8-borderLight hover:text-k8-white"
      }`}
    >
      {children}
      {count != null && <span className="ml-1.5 text-k8-muted">{count}</span>}
    </button>
  );
}

function ExtLink({ href, children, primary }) {
  if (!href) return null;
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className={`inline-flex items-center gap-1 whitespace-nowrap rounded-lg px-2.5 py-1 text-xs font-medium transition-colors ${
        primary
          ? "bg-k8-purple text-k8-dark hover:bg-k8-purpleLight"
          : "border border-k8-border text-k8-mutedLight hover:border-k8-purple hover:text-k8-white"
      }`}
    >
      {children}
      <span aria-hidden>↗</span>
    </a>
  );
}

function ItemRow({ r, platform, expanded, onToggle }) {
  const l = r.listing;
  const link = listingLink(l);
  const hasEstimate = r.estimate.confidence !== "none";

  return (
    <div className={`rounded-2xl border bg-k8-card transition-colors ${expanded ? "border-k8-borderLight" : "border-k8-border"}`}>
      <div className="grid grid-cols-1 gap-3 p-4 md:grid-cols-[minmax(0,1fr)_auto] md:items-center">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className={`rounded-md border px-2 py-0.5 text-[11px] font-semibold tracking-wide ${DECISION_STYLE[r.decision]}`}>
              {r.decision}
            </span>
            <span className="text-xs tabular-nums text-k8-muted">score {Math.round(r.score)}</span>
            <span className="text-xs text-k8-muted">·</span>
            <span className="text-xs capitalize text-k8-muted">{l.category}</span>
          </div>
          <a
            href={link.href}
            target="_blank"
            rel="noopener noreferrer"
            className="mt-1.5 block truncate text-base font-semibold text-k8-white hover:text-k8-purpleLight"
            title={l.title}
          >
            {l.title}
          </a>
          <div className="mt-0.5 text-xs text-k8-mutedLight">
            {sourceLabel(l.source)} · {l.location || "no location"} · {l.condition}
          </div>
        </div>

        <div className="grid grid-cols-4 gap-x-5 gap-y-1 text-right md:min-w-[420px]">
          <Metric label="Cost" value={money(l.price + l.shipping_in)} />
          <Metric label="Resale" value={hasEstimate ? money(r.estimate.value) : "–"} />
          <Metric
            label="Profit"
            value={hasEstimate ? money(r.profit) : "–"}
            accent={!hasEstimate ? "" : r.profit > 0 ? "text-k8-green" : "text-k8-coral"}
          />
          <Metric
            label="ROI"
            value={hasEstimate ? pct(r.roi) : "–"}
            accent={!hasEstimate ? "" : r.roi > 0 ? "text-k8-green" : "text-k8-coral"}
          />
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2 border-t border-k8-border px-4 py-2.5">
        <ExtLink href={link.href} primary={r.decision === "BUY"}>
          {link.label}
        </ExtLink>
        <ExtLink href={soldLink(l.title, platform)}>Sold comps</ExtLink>
        {r.decision === "BUY" && <ExtLink href={sellLink(platform)}>List it</ExtLink>}
        {hasEstimate && (
          <span className="text-xs text-k8-mutedLight">
            Max to pay <span className="font-semibold tabular-nums text-k8-white">{money(r.max_buy)}</span>
          </span>
        )}
        <button onClick={onToggle} className="ml-auto text-xs text-k8-purpleLight hover:text-k8-white">
          {expanded ? "Hide details ▴" : "Details ▾"}
        </button>
      </div>

      {expanded && <Details r={r} platform={platform} />}
    </div>
  );
}

function Metric({ label, value, accent }) {
  return (
    <div>
      <div className="text-[11px] uppercase tracking-wide text-k8-muted">{label}</div>
      <div className={`text-sm font-semibold tabular-nums ${accent || "text-k8-white"}`}>{value}</div>
    </div>
  );
}

function Details({ r, platform }) {
  const l = r.listing;
  const cost = l.price + l.shipping_in;
  return (
    <div className="grid gap-4 border-t border-k8-border p-4 lg:grid-cols-[280px_minmax(0,1fr)]">
      <div>
        <h4 className="mb-2 text-xs uppercase tracking-wide text-k8-muted">Profit math</h4>
        <dl className="space-y-1 text-sm tabular-nums">
          <Line k="Est. resale" v={money(r.estimate.value)} />
          <Line k={`${PLATFORMS.find((p) => p.id === platform)?.label} fees`} v={money(-r.sale_fees)} />
          <Line k="Ship out" v={money(-r.shipping_out)} />
          <Line k="Buy price + ship in" v={money(-cost)} />
          <div className="my-1 border-t border-k8-border" />
          <Line k="Profit" v={money(r.profit)} strong />
        </dl>
        <div className="mt-3 text-xs text-k8-mutedLight">
          Range {money(r.estimate.low)} – {money(r.estimate.high)} ·{" "}
          <span className={CONF_STYLE[r.estimate.confidence]}>{r.estimate.confidence} confidence</span>
        </div>
        <ul className="mt-3 space-y-1 text-xs text-k8-mutedLight">
          {r.reasons.map((reason) => (
            <li key={reason}>• {reason}</li>
          ))}
        </ul>
      </div>

      <div className="min-w-0">
        <h4 className="mb-2 text-xs uppercase tracking-wide text-k8-muted">
          Matched sold comps ({r.comps.length})
        </h4>
        {r.comps.length === 0 ? (
          <p className="text-sm text-k8-mutedLight">No sold items matched this listing.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-[11px] uppercase tracking-wide text-k8-muted">
                  <th className="pb-1 pr-3 font-medium">Sold item</th>
                  <th className="pb-1 pr-3 text-right font-medium">Price</th>
                  <th className="pb-1 pr-3 font-medium">Cond.</th>
                  <th className="pb-1 pr-3 text-right font-medium">Sold</th>
                  <th className="pb-1 font-medium" />
                </tr>
              </thead>
              <tbody>
                {[...r.comps]
                  .sort((a, b) => a.days_ago - b.days_ago)
                  .map((c, i) => (
                    <tr key={i} className="border-t border-k8-border/60">
                      <td className="max-w-[260px] truncate py-1.5 pr-3 text-k8-mutedLight" title={c.title}>{c.title}</td>
                      <td className="py-1.5 pr-3 text-right tabular-nums">{money(c.sold_price)}</td>
                      <td className="py-1.5 pr-3 capitalize text-k8-mutedLight">{c.condition}</td>
                      <td className="whitespace-nowrap py-1.5 pr-3 text-right tabular-nums text-k8-mutedLight">
                        {c.days_ago}d ago
                      </td>
                      <td className="py-1.5 text-right">
                        <a
                          href={soldLink(c.title, c.platform)}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="whitespace-nowrap text-xs text-k8-purpleLight hover:text-k8-white"
                        >
                          {sourceLabel(c.platform)} ↗
                        </a>
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

function Line({ k, v, strong }) {
  return (
    <div className={`flex justify-between ${strong ? "font-semibold text-k8-white" : "text-k8-mutedLight"}`}>
      <dt>{k}</dt>
      <dd>{v}</dd>
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// APP
// ─────────────────────────────────────────────────────────────────────────────
export default function App() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [platform, setPlatform] = useState("ebay");
  const [decision, setDecision] = useState("BUY");
  const [category, setCategory] = useState("all");
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState("score");
  const [expanded, setExpanded] = useState(null);
  const fileRef = useRef(null);

  const load = (json, name) => {
    if (!json?.results || typeof json.results !== "object") {
      throw new Error(`${name} isn't a flip-agent scan export. Make one with dashboard/scripts/export_data.py.`);
    }
    setData(json);
    setPlatform(json.results[json.default_platform] ? json.default_platform : Object.keys(json.results)[0]);
    setExpanded(null);
    setError("");
  };

  useEffect(() => {
    fetch("/data/scan.json")
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`Couldn't load scan data (${r.status}).`))))
      .then((json) => load(json, "scan.json"))
      .catch((e) => setError(e.message));
  }, []);

  const openFile = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    try {
      load(JSON.parse(await file.text()), file.name);
    } catch (err) {
      setError(err.message);
    }
  };

  const rows = data?.results[platform] || [];
  const categories = useMemo(() => [...new Set(rows.map((r) => r.listing.category))].sort(), [rows]);

  const filtered = useMemo(() => {
    const ql = query.trim().toLowerCase();
    return rows
      .filter((r) => decision === "ALL" || r.decision === decision)
      .filter((r) => category === "all" || r.listing.category === category)
      .filter((r) => !ql || r.listing.title.toLowerCase().includes(ql))
      .sort(SORTS[sort]);
  }, [rows, decision, category, query, sort]);

  const buys = rows.filter((r) => r.decision === "BUY");
  const capital = buys.reduce((s, r) => s + r.listing.price + r.listing.shipping_in, 0);
  const profit = buys.reduce((s, r) => s + r.profit, 0);
  const counts = Object.fromEntries(DECISIONS.map((d) => [d.id, d.id === "ALL" ? rows.length : rows.filter((r) => r.decision === d.id).length]));

  return (
    <div className="min-h-screen">
      <header className="border-b border-k8-border bg-k8-card/60">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-3 px-4 py-4">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-k8-purple to-k8-pink text-lg font-bold text-k8-dark">
            ⇄
          </div>
          <div className="mr-auto">
            <h1 className="text-lg font-semibold leading-tight">Flip Agent</h1>
            <p className="text-xs text-k8-muted">
              {data
                ? `${data.source} data · scanned ${new Date(data.generated_at).toLocaleString()}`
                : "Underpriced finds, resale estimates and profit after fees"}
            </p>
          </div>
          <button
            onClick={() => fileRef.current?.click()}
            className="rounded-xl border border-k8-border px-3 py-1.5 text-sm text-k8-mutedLight hover:border-k8-purple hover:text-k8-white"
          >
            Open scan file
          </button>
          <input ref={fileRef} type="file" accept="application/json,.json" className="hidden" onChange={openFile} />
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-6">
        {error && (
          <div className="mb-4 rounded-xl border border-k8-coral/50 bg-k8-coral/10 px-4 py-3 text-sm text-k8-coral">{error}</div>
        )}

        {!data && !error && <p className="text-k8-muted">Loading scan…</p>}

        {data && (
          <>
            <div className="mb-5 flex flex-wrap items-center gap-2">
              <span className="mr-1 text-xs uppercase tracking-wide text-k8-muted">Sell on</span>
              {PLATFORMS.filter((p) => data.results[p.id]).map((p) => (
                <Pill key={p.id} active={platform === p.id} onClick={() => { setPlatform(p.id); setExpanded(null); }}>
                  {p.label}
                </Pill>
              ))}
            </div>

            <section className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
              <Stat label="Suggested buys" value={buys.length} sub={`of ${rows.length} listings scanned`} accent="text-k8-green" />
              <Stat label="Capital to buy all" value={money0(capital)} sub="price + inbound shipping" />
              <Stat label="Projected profit" value={money0(profit)} sub="after fees and shipping" accent="text-k8-green" />
              <Stat
                label="Return on buys"
                value={capital ? pct(profit / capital) : "–"}
                sub={`targets: ${money0(data.targets.min_profit)} and ${pct(data.targets.min_roi)}`}
              />
            </section>

            <div className="mb-4 flex flex-wrap items-center gap-2">
              <div className="flex flex-wrap gap-2">
                {DECISIONS.map((d) => (
                  <Pill key={d.id} active={decision === d.id} onClick={() => setDecision(d.id)} count={counts[d.id]}>
                    {d.label}
                  </Pill>
                ))}
              </div>
              <div className="ml-auto flex w-full flex-wrap gap-2 sm:w-auto">
                <input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Search items"
                  className="w-full rounded-xl sm:w-44 border border-k8-border bg-k8-card px-3 py-1.5 text-sm text-k8-white placeholder:text-k8-muted focus:border-k8-purple focus:outline-none"
                />
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="rounded-xl border border-k8-border bg-k8-card px-2 py-1.5 text-sm capitalize text-k8-white focus:border-k8-purple focus:outline-none"
                >
                  <option value="all">All categories</option>
                  {categories.map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
                <select
                  value={sort}
                  onChange={(e) => setSort(e.target.value)}
                  className="rounded-xl border border-k8-border bg-k8-card px-2 py-1.5 text-sm text-k8-white focus:border-k8-purple focus:outline-none"
                >
                  <option value="score">Sort: score</option>
                  <option value="profit">Sort: profit</option>
                  <option value="roi">Sort: ROI</option>
                  <option value="cost">Sort: cheapest</option>
                </select>
              </div>
            </div>

            <div className="space-y-3">
              {filtered.length === 0 && (
                <p className="rounded-2xl border border-k8-border bg-k8-card p-6 text-center text-sm text-k8-muted">
                  Nothing matches these filters.
                </p>
              )}
              {filtered.map((r) => (
                <ItemRow
                  key={r.listing.id}
                  r={r}
                  platform={platform}
                  expanded={expanded === r.listing.id}
                  onToggle={() => setExpanded(expanded === r.listing.id ? null : r.listing.id)}
                />
              ))}
            </div>

            <p className="mt-8 text-xs leading-relaxed text-k8-muted">
              Listings without a saved URL link to a search for that title on the marketplace they came from.
              Fee rates are approximate. Check each marketplace's current fees before buying.
            </p>
          </>
        )}
      </main>
    </div>
  );
}
