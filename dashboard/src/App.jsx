import { useEffect, useMemo, useRef, useState } from "react";
import FindPanel from "./FindPanel";
import { buyLinks, sellLink, sendToFlipShop, soldLink, sourceLabel } from "./links";

// ─────────────────────────────────────────────────────────────────────────────
// FORMATTING
// ─────────────────────────────────────────────────────────────────────────────
const money = (x) =>
  x == null ? "–" : `${x < 0 ? "-" : ""}$${Math.abs(x).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const money0 = (x) => `${x < 0 ? "-" : ""}$${Math.abs(Math.round(x)).toLocaleString("en-US")}`;
const pct = (x) => `${Math.round(x * 100)}%`;
const unitCost = (l) => l.price + l.shipping_in;
const qty = (l) => l.quantity || 1;
// A row is one listing; a lot or wholesale order buys `quantity` units of it.
const lotCost = (l) => unitCost(l) * qty(l);
const lotProfit = (r) => r.profit * qty(r.listing);

const PLATFORMS = [
  { id: "ebay", label: "eBay" },
  { id: "mercari", label: "Mercari" },
  { id: "poshmark", label: "Poshmark" },
  { id: "facebook", label: "FB Marketplace", note: "Local pickup: no fees or shipping, priced from the same sold comps" },
];
const platformLabel = (id) => PLATFORMS.find((p) => p.id === id)?.label || sourceLabel(id);

const DECISIONS = [
  { id: "BUDGET", label: "In budget" },
  { id: "BUY", label: "All buys" },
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

const CATEGORY_ICON = { electronics: "🎧", home: "🏠", clothing: "🧥", toys: "🧸", accessories: "💍", beauty: "💄" };

const SORTS = {
  score: (a, b) => b.score - a.score,
  profit: (a, b) => b.profit - a.profit,
  roi: (a, b) => b.roi - a.roi,
  cost: (a, b) => a.listing.price - b.listing.price,
};

// ─────────────────────────────────────────────────────────────────────────────
// BUDGET
// ─────────────────────────────────────────────────────────────────────────────
const BUDGET_KEY = "flip-agent.budget";
const DEFAULT_BUDGET = { bankroll: 1000, spendCap: 500, perItemCap: 250, maxItems: 0 };

function loadBudget() {
  try {
    return { ...DEFAULT_BUDGET, ...JSON.parse(localStorage.getItem(BUDGET_KEY) || "{}") };
  } catch {
    return DEFAULT_BUDGET;
  }
}

/** Fill the budget with BUYs in priority order. Returns a status per listing id. */
function planBuys(buys, budget) {
  const limit = Math.min(budget.bankroll || 0, budget.spendCap || Infinity);
  const status = {};
  let spent = 0;
  let count = 0;
  for (const r of [...buys].sort(SORTS.score)) {
    const cost = lotCost(r.listing);
    if (budget.perItemCap && unitCost(r.listing) > budget.perItemCap) status[r.listing.id] = { ok: false, why: "Over per-item cap" };
    else if (budget.maxItems && count >= budget.maxItems) status[r.listing.id] = { ok: false, why: "Over item limit" };
    else if (spent + cost > limit) status[r.listing.id] = { ok: false, why: "Over spend cap" };
    else {
      spent += cost;
      count += 1;
      status[r.listing.id] = { ok: true, rank: count };
    }
  }
  const planned = buys.filter((r) => status[r.listing.id]?.ok);
  const profit = planned.reduce((s, r) => s + lotProfit(r), 0);
  return { status, spent, limit, count, profit, planned };
}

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

function Pill({ active, onClick, children, count, title }) {
  return (
    <button
      onClick={onClick}
      title={title}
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

function ExtLink({ href, children, primary, title }) {
  if (!href) return null;
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      title={title}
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

function MoneyInput({ label, hint, value, onChange, placeholder }) {
  return (
    <label className="block">
      <span className="text-xs uppercase tracking-wide text-k8-muted">{label}</span>
      <div className="mt-1 flex items-center rounded-xl border border-k8-border bg-k8-dark focus-within:border-k8-purple">
        {placeholder !== "items" && <span className="pl-3 text-sm text-k8-muted">$</span>}
        <input
          type="number"
          min="0"
          step="1"
          inputMode="numeric"
          value={value || ""}
          placeholder={placeholder === "items" ? "No limit" : "No cap"}
          onChange={(e) => onChange(Math.max(0, Number(e.target.value) || 0))}
          className="w-full min-w-0 bg-transparent px-2 py-1.5 text-sm tabular-nums text-k8-white placeholder:text-k8-muted focus:outline-none"
        />
      </div>
      {hint && <span className="mt-1 block text-[11px] text-k8-muted">{hint}</span>}
    </label>
  );
}

function BudgetPanel({ budget, setBudget, plan, buys }) {
  const set = (k) => (v) => setBudget({ ...budget, [k]: v });
  const used = plan.limit && isFinite(plan.limit) ? Math.min(1, plan.spent / plan.limit) : 0;
  const skipped = buys.length - plan.count;
  return (
    <section className="mb-6 rounded-2xl border border-k8-border bg-k8-card p-4">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-sm font-semibold">Buying budget</h2>
        <button onClick={() => setBudget(DEFAULT_BUDGET)} className="text-xs text-k8-muted hover:text-k8-white">
          Reset
        </button>
      </div>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <MoneyInput label="Starting budget" hint="Cash set aside for flipping" value={budget.bankroll} onChange={set("bankroll")} />
        <MoneyInput label="Total spend cap" hint="Most to spend this round" value={budget.spendCap} onChange={set("spendCap")} />
        <MoneyInput label="Per-item cap" hint="Skip anything pricier per unit" value={budget.perItemCap} onChange={set("perItemCap")} />
        <MoneyInput label="Max items" hint="Leave blank for no limit" value={budget.maxItems} onChange={set("maxItems")} placeholder="items" />
      </div>

      <div className="mt-4">
        <div className="mb-1 flex flex-wrap justify-between gap-2 text-xs text-k8-mutedLight">
          <span>
            Planned spend <span className="font-semibold tabular-nums text-k8-white">{money0(plan.spent)}</span> of{" "}
            {isFinite(plan.limit) ? money0(plan.limit) : "no cap"}
          </span>
          <span>
            {plan.count} of {buys.length} buys fit{skipped > 0 ? ` · ${skipped} skipped` : ""}
          </span>
        </div>
        <div className="h-2 overflow-hidden rounded-full bg-k8-surface">
          <div className="h-full rounded-full bg-gradient-to-r from-k8-purple to-k8-green" style={{ width: `${used * 100}%` }} />
        </div>
      </div>

      <div className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Mini label="Cash left after buying" value={money0((budget.bankroll || 0) - plan.spent)} />
        <Mini label="Projected profit" value={money0(plan.profit)} accent="text-k8-green" />
        <Mini label="Return on spend" value={plan.spent ? pct(plan.profit / plan.spent) : "–"} />
        <Mini label="Budget after selling" value={money0((budget.bankroll || 0) + plan.profit)} accent="text-k8-green" />
      </div>
    </section>
  );
}

function Mini({ label, value, accent }) {
  return (
    <div className="rounded-xl bg-k8-surface/60 px-3 py-2">
      <div className="text-[11px] uppercase tracking-wide text-k8-muted">{label}</div>
      <div className={`text-lg font-semibold tabular-nums ${accent || "text-k8-white"}`}>{value}</div>
    </div>
  );
}

function Photo({ image, category, title }) {
  const [broken, setBroken] = useState(false);
  const stock = image && image.source !== "listing";
  return (
    <div className="relative h-24 w-24 shrink-0 overflow-hidden rounded-xl border border-k8-border bg-k8-surface sm:h-28 sm:w-28">
      {image && !broken ? (
        <img
          src={image.url}
          alt={title}
          loading="lazy"
          onError={() => setBroken(true)}
          className="h-full w-full object-cover"
          title={stock ? `Stock photo: ${image.author || "unknown"} · ${image.license} · ${image.source}` : title}
        />
      ) : (
        <div className="flex h-full w-full items-center justify-center text-3xl opacity-60">{CATEGORY_ICON[category] || "📦"}</div>
      )}
      {stock && !broken && (
        <span className="absolute bottom-1 left-1 rounded bg-k8-dark/80 px-1 text-[9px] uppercase tracking-wide text-k8-mutedLight">
          Stock
        </span>
      )}
    </div>
  );
}

function Metric({ label, value, accent, sub, title }) {
  return (
    <div title={title}>
      <div className="text-[11px] uppercase tracking-wide text-k8-muted">{label}</div>
      <div className={`text-sm font-semibold tabular-nums ${accent || "text-k8-white"}`}>{value}</div>
      {sub && <div className="text-[10px] tabular-nums text-k8-muted">{sub}</div>}
    </div>
  );
}

function ItemRow({ r, sellOptions, plan, expanded, onToggle }) {
  const l = r.listing;
  const { own, compare } = buyLinks(l);
  const hasEstimate = r.estimate.confidence !== "none";
  const n = qty(l);
  const asking = r.estimate.basis === "asking";
  const best = sellOptions.reduce((a, b) => (b.profit > a.profit ? b : a), sellOptions[0]);

  return (
    <div className={`rounded-2xl border bg-k8-card transition-colors ${expanded ? "border-k8-borderLight" : "border-k8-border"}`}>
      <div className="flex gap-4 p-4">
        <Photo image={r.image} category={l.category} title={l.title} />

        <div className="grid min-w-0 flex-1 grid-cols-1 gap-3 md:grid-cols-[minmax(0,1fr)_auto] md:items-start">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className={`rounded-md border px-2 py-0.5 text-[11px] font-semibold tracking-wide ${DECISION_STYLE[r.decision]}`}>
                {r.decision}
              </span>
              {plan &&
                (plan.ok ? (
                  <span className="rounded-md bg-k8-purple/20 px-2 py-0.5 text-[11px] font-semibold text-k8-purpleLight">
                    In budget · #{plan.rank}
                  </span>
                ) : (
                  <span className="rounded-md bg-k8-coral/10 px-2 py-0.5 text-[11px] font-medium text-k8-coral">{plan.why}</span>
                ))}
              <span className="text-xs tabular-nums text-k8-muted">score {Math.round(r.score)}</span>
              <span className="text-xs capitalize text-k8-muted">· {l.category}</span>
            </div>
            <a
              href={own.href}
              target="_blank"
              rel="noopener noreferrer"
              className="mt-1.5 block truncate text-base font-semibold text-k8-white hover:text-k8-purpleLight"
              title={l.title}
            >
              {l.title}
            </a>
            <div className="mt-0.5 text-xs text-k8-mutedLight">
              {sourceLabel(l.source)}
              {l.seller ? ` · ${l.seller}` : ""} · {l.location || "no location"} · {l.condition}
              {hasEstimate && (
                <>
                  {" "}· Max to pay <span className="font-semibold tabular-nums text-k8-white">{money(r.max_buy)}</span>
                </>
              )}
            </div>
          </div>

          <div className="grid grid-cols-4 gap-x-5 gap-y-1 text-right md:min-w-[400px]">
            <Metric
              label={n > 1 ? "Cost / unit" : "Cost"}
              value={money(unitCost(l))}
              sub={n > 1 ? `× ${n} = ${money(lotCost(l))}` : l.shipping_in ? `incl. ${money(l.shipping_in)} ship` : ""}
            />
            <Metric
              label="Resale"
              value={hasEstimate ? money(r.estimate.value) : "–"}
              sub={hasEstimate ? (asking ? "from asking prices" : "from sold prices") : "no comps"}
              title={asking ? "eBay sold data isn't available, so this is the low end of current asking prices" : undefined}
            />
            <Metric
              label={n > 1 ? "Profit / unit" : "Profit"}
              value={hasEstimate ? money(r.profit) : "–"}
              sub={hasEstimate && n > 1 ? `lot ${money(lotProfit(r))}` : ""}
              accent={!hasEstimate ? "" : r.profit > 0 ? "text-k8-green" : "text-k8-coral"}
            />
            <Metric label="ROI" value={hasEstimate ? pct(r.roi) : "–"} accent={!hasEstimate ? "" : r.roi > 0 ? "text-k8-green" : "text-k8-coral"} />
          </div>
        </div>
      </div>

      <div className="space-y-2 border-t border-k8-border px-4 py-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="w-12 shrink-0 text-[11px] uppercase tracking-wide text-k8-muted">Buy</span>
          <ExtLink href={own.href} primary title={own.direct ? "Opens this exact listing" : "No listing URL; searches for the item"}>
            {own.direct ? `${own.label} · ${money(l.price)}` : own.label}
          </ExtLink>
          <span className="ml-1 text-[11px] text-k8-muted">Compare:</span>
          {compare.map((b) => (
            <a
              key={b.id}
              href={b.href}
              target="_blank"
              rel="noopener noreferrer"
              title={`Search ${b.label} for this item`}
              className="whitespace-nowrap text-xs text-k8-mutedLight underline decoration-k8-border underline-offset-2 hover:text-k8-white"
            >
              {b.label}
            </a>
          ))}
        </div>
        {hasEstimate && (
          <div className="flex flex-wrap items-center gap-2">
            <span className="w-12 shrink-0 text-[11px] uppercase tracking-wide text-k8-muted">Sell</span>
            {sellOptions.map((s) => (
              <a
                key={s.platform}
                href={sellLink(s.platform)}
                target="_blank"
                rel="noopener noreferrer"
                title={`List it on ${platformLabel(s.platform)}: fees ${money(s.sale_fees)}, ship ${money(s.shipping_out)}${s.platform === "facebook" ? " (local pickup)" : ""}`}
                className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg border px-2.5 py-1 text-xs transition-colors ${
                  s === best && s.profit > 0
                    ? "border-k8-green/50 bg-k8-green/10 text-k8-white hover:border-k8-green"
                    : "border-k8-border text-k8-mutedLight hover:border-k8-purple hover:text-k8-white"
                }`}
              >
                <span className="font-medium">{platformLabel(s.platform)}</span>
                <span className={`tabular-nums ${s.profit > 0 ? "text-k8-green" : "text-k8-coral"}`}>
                  {s.profit > 0 ? "+" : ""}
                  {money0(s.profit)}
                </span>
                {s === best && s.profit > 0 && <span className="text-[10px] uppercase text-k8-green">best</span>}
                <span aria-hidden>↗</span>
              </a>
            ))}
          </div>
        )}
        <div className="flex justify-end">
          <button onClick={onToggle} className="text-xs text-k8-purpleLight hover:text-k8-white">
            {expanded ? "Hide details ▴" : "Profit math, comps & photo credit ▾"}
          </button>
        </div>
      </div>

      {expanded && <Details r={r} sellOptions={sellOptions} />}
    </div>
  );
}

function Details({ r, sellOptions }) {
  const l = r.listing;
  return (
    <div className="space-y-5 border-t border-k8-border p-4">
      <div className="grid gap-5 lg:grid-cols-[260px_minmax(0,1fr)]">
        <div>
          <h4 className="mb-2 text-xs uppercase tracking-wide text-k8-muted">
            Profit math · {platformLabel(r.platform)}
            {qty(l) > 1 ? " · per unit" : ""}
          </h4>
          <dl className="space-y-1 text-sm tabular-nums">
            <Line k="Est. resale" v={money(r.estimate.value)} />
            <Line k="Platform fees" v={money(-r.sale_fees)} />
            <Line k="Ship out" v={money(-r.shipping_out)} />
            <Line k="Buy price + ship in" v={money(-unitCost(l))} />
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
          <h4 className="mb-2 text-xs uppercase tracking-wide text-k8-muted">Where to sell</h4>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-[11px] uppercase tracking-wide text-k8-muted">
                  <th className="pb-1 pr-3 font-medium">Platform</th>
                  <th className="pb-1 pr-3 text-right font-medium">Fees</th>
                  <th className="pb-1 pr-3 text-right font-medium">Ship</th>
                  <th className="pb-1 pr-3 text-right font-medium">Profit</th>
                  <th className="pb-1 pr-3 text-right font-medium">ROI</th>
                  <th className="pb-1 font-medium" />
                </tr>
              </thead>
              <tbody>
                {[...sellOptions].sort(SORTS.profit).map((s) => (
                  <tr key={s.platform} className="border-t border-k8-border/60">
                    <td className="py-1.5 pr-3">
                      {platformLabel(s.platform)}
                      {s.platform === "facebook" && <span className="ml-1 text-[10px] text-k8-muted">local</span>}{" "}
                      <span className={`ml-1 text-[10px] font-semibold ${DECISION_STYLE[s.decision].split(" ")[1]}`}>{s.decision}</span>
                    </td>
                    <td className="py-1.5 pr-3 text-right tabular-nums text-k8-mutedLight">{money(s.sale_fees)}</td>
                    <td className="py-1.5 pr-3 text-right tabular-nums text-k8-mutedLight">{money(s.shipping_out)}</td>
                    <td className={`py-1.5 pr-3 text-right tabular-nums ${s.profit > 0 ? "text-k8-green" : "text-k8-coral"}`}>{money(s.profit)}</td>
                    <td className="py-1.5 pr-3 text-right tabular-nums">{pct(s.roi)}</td>
                    <td className="whitespace-nowrap py-1.5 text-right text-xs">
                      <a href={soldLink(l.title, s.platform)} target="_blank" rel="noopener noreferrer" className="text-k8-purpleLight hover:text-k8-white">
                        Sold ↗
                      </a>
                      <a href={sellLink(s.platform)} target="_blank" rel="noopener noreferrer" className="ml-3 text-k8-purpleLight hover:text-k8-white">
                        List ↗
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div className="min-w-0">
        <h4 className="mb-2 text-xs uppercase tracking-wide text-k8-muted">
          {r.estimate.basis === "asking" ? "Comparable eBay listings (asking prices)" : "Matched sold comps"} ({r.comps.length})
        </h4>
        {r.comps.length === 0 ? (
          <p className="text-sm text-k8-mutedLight">No comparable items were found to price this against.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-[11px] uppercase tracking-wide text-k8-muted">
                  <th className="pb-1 pr-3 font-medium">Item</th>
                  <th className="pb-1 pr-3 text-right font-medium">Price</th>
                  <th className="pb-1 pr-3 font-medium">Cond.</th>
                  <th className="pb-1 pr-3 text-right font-medium">Status</th>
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
                        {c.kind === "asking" ? "listed now" : `sold ${c.days_ago}d ago`}
                      </td>
                      <td className="py-1.5 text-right">
                        <a
                          href={c.url || soldLink(c.title, c.platform)}
                          target="_blank"
                          rel="noopener noreferrer"
                          title={c.url ? "Open this listing" : "Search sold listings"}
                          className="whitespace-nowrap text-xs text-k8-purpleLight hover:text-k8-white"
                        >
                          {c.url ? "View" : sourceLabel(c.platform)} ↗
                        </a>
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {r.image && r.image.source !== "listing" && (
        <p className="text-[11px] text-k8-muted">
          Stock photo, not the seller's: {r.image.author ? `${r.image.author}, ` : ""}
          {r.image.license} via{" "}
          <a href={r.image.page} target="_blank" rel="noopener noreferrer" className="text-k8-purpleLight hover:text-k8-white">
            {r.image.source} ↗
          </a>
        </p>
      )}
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
  const [decision, setDecision] = useState("BUDGET");
  const [category, setCategory] = useState("all");
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState("score");
  const [expanded, setExpanded] = useState(() => decodeURIComponent(window.location.hash.slice(1)) || null);
  const [budget, setBudget] = useState(loadBudget);
  const [busy, setBusy] = useState(false);
  const fileRef = useRef(null);

  useEffect(() => {
    try {
      localStorage.setItem(BUDGET_KEY, JSON.stringify(budget));
    } catch {
      // storage blocked: the budget still works for this visit
    }
  }, [budget]);

  const load = (json, name) => {
    if (!json?.results || typeof json.results !== "object") {
      throw new Error(`${name} isn't a flip-agent scan export. Make one with dashboard/scripts/export_data.py.`);
    }
    const p = json.results[json.default_platform] ? json.default_platform : Object.keys(json.results)[0];
    setData(json);
    setPlatform(p);
    setQuery("");
    setCategory("all");
    // Fresh results open on the budget view when anything is a buy, else on everything found.
    setDecision((json.results[p] || []).some((r) => r.decision === "BUY") ? "BUDGET" : "ALL");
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

  // Every platform's evaluation of each listing, for the "where to sell" options.
  const byListing = useMemo(() => {
    const out = {};
    for (const rows of Object.values(data?.results || {})) {
      for (const r of rows) (out[r.listing.id] ||= []).push(r);
    }
    return out;
  }, [data]);

  // "best" evaluates each listing on the platform where it makes the most profit.
  const rows = useMemo(() => {
    if (!data) return [];
    if (platform !== "best") return data.results[platform] || [];
    return Object.values(byListing).map((opts) => opts.reduce((a, b) => (b.profit > a.profit ? b : a)));
  }, [data, platform, byListing]);

  const categories = useMemo(() => [...new Set(rows.map((r) => r.listing.category))].sort(), [rows]);

  // Category and search narrow everything below, the budget plan included, so
  // the plan fills with the items you're looking at.
  const base = useMemo(() => {
    const ql = query.trim().toLowerCase();
    return rows
      .filter((r) => category === "all" || r.listing.category === category)
      .filter((r) => !ql || r.listing.title.toLowerCase().includes(ql));
  }, [rows, category, query]);
  const buys = useMemo(() => base.filter((r) => r.decision === "BUY"), [base]);
  const plan = useMemo(() => planBuys(buys, budget), [buys, budget]);

  const filtered = useMemo(() => {
    if (decision === "BUDGET") {
      const inPlan = plan.planned;
      return sort === "score" ? [...inPlan].sort((a, b) => plan.status[a.listing.id].rank - plan.status[b.listing.id].rank) : [...inPlan].sort(SORTS[sort]);
    }
    return base.filter((r) => decision === "ALL" || r.decision === decision).sort(SORTS[sort]);
  }, [base, plan, decision, sort]);

  const counts = Object.fromEntries(
    DECISIONS.map((d) => [d.id, d.id === "ALL" ? base.length : d.id === "BUDGET" ? plan.count : base.filter((r) => r.decision === d.id).length])
  );
  const allBuyCost = buys.reduce((s, r) => s + lotCost(r.listing), 0);
  const allBuyProfit = buys.reduce((s, r) => s + lotProfit(r), 0);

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
              {!data
                ? "Underpriced finds, resale estimates and profit after fees"
                : data.source === "live"
                  ? `Live results for "${data.query}" · ${new Date(data.generated_at).toLocaleString()}`
                  : data.source === "sample"
                    ? "Demo data"
                    : `Your ${data.source} items, priced ${new Date(data.generated_at).toLocaleString()}`}
            </p>
          </div>
          <a
            href="/shop"
            className="rounded-xl border border-k8-border px-3 py-1.5 text-sm text-k8-mutedLight hover:border-k8-purple hover:text-k8-white"
          >
            Flip shop
          </a>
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
        {error && <div className="mb-4 rounded-xl border border-k8-coral/50 bg-k8-coral/10 px-4 py-3 text-sm text-k8-coral">{error}</div>}

        <FindPanel onResult={(json) => load(json, "results")} busy={busy} setBusy={setBusy} />

        {!data && !error && <p className="text-k8-muted">Loading scan…</p>}

        {data?.notes?.length > 0 && (
          <div className="mb-5 rounded-xl border border-k8-border bg-k8-surface/60 px-4 py-3 text-xs text-k8-mutedLight">
            <ul className="space-y-1">
              {data.notes.map((n) => (
                <li key={n}>• {n}</li>
              ))}
            </ul>
          </div>
        )}

        {data?.source === "sample" && (
          <div className="mb-5 rounded-xl border border-k8-amber/50 bg-k8-amber/10 px-4 py-3 text-sm text-k8-amber">
            <strong>Demo data, not real listings.</strong> These items and prices are made-up examples bundled with flip-agent, so
            they won't match anything for sale. Search above to load real listings with exact prices and direct links.
          </div>
        )}

        {data && (
          <>
            <div className="mb-5 flex flex-wrap items-center gap-2">
              <span className="mr-1 text-xs uppercase tracking-wide text-k8-muted">Sell on</span>
              <Pill active={platform === "best"} onClick={() => setPlatform("best")} title="Each item on the platform where it makes the most profit">
                Best per item
              </Pill>
              {PLATFORMS.filter((p) => data.results[p.id]).map((p) => (
                <Pill key={p.id} active={platform === p.id} onClick={() => setPlatform(p.id)} title={p.note}>
                  {p.label}
                </Pill>
              ))}
            </div>

            <section className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
              <Stat label="Suggested buys" value={buys.length} sub={`of ${base.length} listings${base.length < rows.length ? " shown" : " scanned"}`} accent="text-k8-green" />
              <Stat label="Cost to buy all" value={money0(allBuyCost)} sub="price + inbound shipping, all units" />
              <Stat label="Profit if all sell" value={money0(allBuyProfit)} sub="after fees and shipping" accent="text-k8-green" />
              <Stat
                label="Return on all buys"
                value={allBuyCost ? pct(allBuyProfit / allBuyCost) : "–"}
                sub={`targets: ${money0(data.targets.min_profit)} and ${pct(data.targets.min_roi)}`}
              />
            </section>

            <BudgetPanel budget={budget} setBudget={setBudget} plan={plan} buys={buys} />

            <div className="mb-4 flex flex-wrap items-center gap-2">
              <div className="flex flex-wrap gap-2">
                {DECISIONS.map((d) => (
                  <Pill key={d.id} active={decision === d.id} onClick={() => setDecision(d.id)} count={counts[d.id]}>
                    {d.label}
                  </Pill>
                ))}
              </div>
              {data.source !== "sample" && filtered.some((r) => r.listing.url) && (
                <button
                  onClick={() => {
                    try {
                      sendToFlipShop(filtered.filter((r) => r.listing.url).slice(0, 40));
                    } catch {
                      setError("This browser is blocking storage, so items can't be sent to Flip shop.");
                    }
                  }}
                  className="rounded-xl bg-k8-purple px-3 py-1.5 text-sm font-semibold text-k8-dark hover:bg-k8-purpleLight"
                >
                  Plan these in Flip shop
                </button>
              )}
              <div className="ml-auto flex w-full flex-wrap gap-2 sm:w-auto">
                <input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Filter results"
                  className="w-full rounded-xl border border-k8-border bg-k8-card px-3 py-1.5 text-sm text-k8-white placeholder:text-k8-muted focus:border-k8-purple focus:outline-none sm:w-44"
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
                  {decision === "BUDGET" && buys.length
                    ? "No suggested buys fit this budget. Raise the spend cap or per-item cap, or look at All buys."
                    : "Nothing matches these filters."}
                </p>
              )}
              {filtered.map((r) => (
                <ItemRow
                  key={r.listing.id}
                  r={r}
                  sellOptions={byListing[r.listing.id] || [r]}
                  plan={r.decision === "BUY" ? plan.status[r.listing.id] : null}
                  expanded={expanded === r.listing.id}
                  onToggle={() => {
                    const next = expanded === r.listing.id ? null : r.listing.id;
                    setExpanded(next);
                    history.replaceState(null, "", next ? `#${encodeURIComponent(next)}` : window.location.pathname);
                  }}
                />
              ))}
            </div>

            <p className="mt-8 text-xs leading-relaxed text-k8-muted">
              The Buy button opens the exact listing at the price shown; the Compare links search other marketplaces for the same
              item. Resale estimates come from eBay: sold prices when your keys have sold-data access, otherwise the low end of
              current asking prices. AliExpress prices exclude shipping, which is usually free but check at checkout. Prices change,
              so confirm before buying. The budget fills with suggested buys in score order (whole lots for bulk items) and is
              saved in this browser, as are your targets. Fee rates are approximate.
            </p>
          </>
        )}
      </main>
    </div>
  );
}
