// Links for listings and comps. Sample listings have no real URL, so when a
// listing has none we link a search for its title on the marketplace it came from.

import SITES from "../../src/flip_agent/data/sites.json";

const q = (s) => encodeURIComponent(s);
const words = (s) => s.trim().split(/\s+/);

/** Fill a site's search URL (see sites.json) with search text. */
const fill = (url, t) => url.replace("{q}", q(t)).replace("{dash}", q(words(t).join("-"))).replace("{under}", q(words(t).join("_")));
const onHost = (url, host) => {
  try {
    return new URL(url).hostname.split(".").includes(host);
  } catch {
    return false;
  }
};

/** The buy site a link belongs to, or null. */
export const siteFromUrl = (url) => SITES.buy.find((s) => onHost(url, s.host)) || null;

const CRAIGSLIST_CITIES = {
  "los angeles": "losangeles",
  pasadena: "losangeles",
  "san francisco": "sfbay",
  "san diego": "sandiego",
  seattle: "seattle",
  "new york": "newyork",
  chicago: "chicago",
  austin: "austin",
};

function craigslistHost(location = "") {
  const city = location.split(",")[0].trim().toLowerCase();
  return CRAIGSLIST_CITIES[city] ? `https://${CRAIGSLIST_CITIES[city]}.craigslist.org` : null;
}

const google = (title, site) => `https://www.google.com/search?q=${q(site ? `${title} site:${site}` : title)}`;

const SOURCE_SEARCH = {
  craigslist: (t, loc) => {
    const host = craigslistHost(loc);
    return host ? `${host}/search/sss?query=${q(t)}` : google(t, "craigslist.org");
  },
  poshmark: (t) => `https://poshmark.com/search?query=${q(t)}`,
  ...Object.fromEntries(SITES.buy.map((s) => [s.id, (t) => fill(s.url, t)])),
};

const SOURCE_LABEL = {
  craigslist: "Craigslist",
  poshmark: "Poshmark",
  ...Object.fromEntries(SITES.buy.map((s) => [s.id, s.name])),
  wholesale: "Wholesale",
  import: "Imported",
};

export const sourceLabel = (source) =>
  SOURCE_LABEL[source] || source.replace(/\b\w/g, (c) => c.toUpperCase());

/** Where to go to buy the item: its own URL, or a search on its source. */
export function listingLink(listing) {
  if (listing.url) return { href: listing.url, label: `Open on ${sourceLabel(listing.source)}`, direct: true };
  const search = SOURCE_SEARCH[listing.source];
  if (search) {
    return { href: search(listing.title, listing.location), label: `Search ${sourceLabel(listing.source)}`, direct: false };
  }
  return { href: google(listing.title), label: "Search the web", direct: false };
}

const BUY_ELSEWHERE = [...SITES.buy.map((s) => [s.id, SOURCE_SEARCH[s.id]]), ["craigslist", SOURCE_SEARCH.craigslist]];

/** Short search text for a long marketplace title. */
export function searchText(title) {
  return title.split(/\s+/).slice(0, 7).join(" ");
}

/** The listing itself (a direct link when it has a URL), then searches for the
 * same item on other marketplaces to compare prices (eBay is Buy It Now,
 * cheapest first). */
export function buyLinks(listing) {
  const own = listingLink(listing);
  const text = searchText(listing.title);
  const compare = BUY_ELSEWHERE.filter(([id]) => id !== listing.source).map(([id, search]) => ({
    id,
    label: sourceLabel(id),
    href: search(text, listing.location),
  }));
  return { own: { ...own, id: listing.source }, compare };
}

/** Recently sold listings for a title, to check the resale estimate. */
export function soldLink(title, platform = "ebay") {
  const id = { facebook: "fb_local", local: "fb_local" }[platform] || platform;
  return fill((SITES.sell.find((s) => s.id === id) || SITES.sell[0]).url, title);
}

/** Where to list it for sale. */
export function sellLink(platform) {
  return {
    ebay: "https://www.ebay.com/sl/sell",
    mercari: "https://www.mercari.com/sell/",
    poshmark: "https://poshmark.com/create-listing",
    facebook: "https://www.facebook.com/marketplace/create/item",
  }[platform];
}

const COLUMNS = ["name", "source", "lot_price", "units", "inbound_shipping", "sell_price", "sell_through", "platform", "url", "sell_url", "sell_url_price", "checked", "note", "image", "product_id"];

/** Hand results to the Flip shop page (same site, so via this browser's storage).
 * Each keeps its own listing link and price, and the eBay listing closest to the
 * resale estimate, whose price becomes the selling price so the two match. */
export function sendToFlipShop(rows) {
  const checked = new Date().toLocaleDateString("en-CA");
  const items = rows.map((r) => {
    const l = r.listing;
    const units = l.quantity || 1;
    const comp = (r.comps || [])
      .filter((c) => c.url && c.sold_price > 0)
      .sort((a, b) => Math.abs(a.sold_price - r.estimate.value) - Math.abs(b.sold_price - r.estimate.value))[0];
    return {
      name: l.title,
      source: sourceLabel(l.source),
      lot_price: (l.price * units).toFixed(2),
      units,
      inbound_shipping: (l.shipping_in * units).toFixed(2),
      sell_price: comp ? comp.sold_price.toFixed(2) : "",
      sell_through: 0.5,
      platform: "ebay",
      url: l.url,
      sell_url: comp?.url || "",
      sell_url_price: "",
      checked,
      note: comp?.kind === "asking" ? "The eBay link is a current asking price including shipping, not a completed sale." : "",
      image: l.image_url,
      product_id: l.id.replace(/\W+/g, "-") + (l.id.startsWith("import:") ? `-${Date.now()}` : ""),
    };
  });
  const cell = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const csv = [COLUMNS.join(","), ...items.map((it) => COLUMNS.map((c) => cell(it[c])).join(","))].join("\n");
  localStorage.setItem("flipshop:import", csv);
  window.location.href = "/shop";
}
