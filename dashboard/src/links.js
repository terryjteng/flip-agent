// Links for listings and comps. Sample listings have no real URL, so when a
// listing has none we link a search for its title on the marketplace it came from.

const q = (s) => encodeURIComponent(s);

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
  offerup: (t) => `https://offerup.com/search?q=${q(t)}`,
  facebook: (t) => `https://www.facebook.com/marketplace/search/?query=${q(t)}`,
  goodwill: (t) => `https://shopgoodwill.com/categories/listing?st=${q(t)}`,
  ebay: (t) => `https://www.ebay.com/sch/i.html?_nkw=${q(t)}`,
  mercari: (t) => `https://www.mercari.com/search/?keyword=${q(t)}`,
  poshmark: (t) => `https://poshmark.com/search?query=${q(t)}`,
};

const SOURCE_LABEL = {
  craigslist: "Craigslist",
  offerup: "OfferUp",
  facebook: "FB Marketplace",
  goodwill: "ShopGoodwill",
  ebay: "eBay",
  mercari: "Mercari",
  poshmark: "Poshmark",
};

export const sourceLabel = (source) =>
  SOURCE_LABEL[source] || source.replace(/\b\w/g, (c) => c.toUpperCase());

/** Where to go to buy the item: its own URL, or a search on its source. */
export function listingLink(listing) {
  if (listing.url) return { href: listing.url, label: `Open on ${sourceLabel(listing.source)}`, direct: true };
  const search = SOURCE_SEARCH[listing.source];
  if (search) {
    return { href: search(listing.title, listing.location), label: `Find on ${sourceLabel(listing.source)}`, direct: false };
  }
  return { href: google(listing.title), label: "Search the web", direct: false };
}

const BUY_ELSEWHERE = [
  ["ebay", (t) => `https://www.ebay.com/sch/i.html?_nkw=${q(t)}&LH_BIN=1&_sop=15`],
  ["facebook", SOURCE_SEARCH.facebook],
  ["offerup", SOURCE_SEARCH.offerup],
  ["craigslist", SOURCE_SEARCH.craigslist],
  ["mercari", SOURCE_SEARCH.mercari],
  ["goodwill", SOURCE_SEARCH.goodwill],
];

/** Every place to buy it: the listing itself first, then searches on other
 * marketplaces (eBay is Buy It Now, cheapest first). */
export function buyLinks(listing) {
  const own = listingLink(listing);
  const others = BUY_ELSEWHERE.filter(([id]) => id !== listing.source).map(([id, search]) => ({
    id,
    label: sourceLabel(id),
    href: search(listing.title, listing.location),
  }));
  return [{ id: listing.source, label: own.label, href: own.href, primary: true }, ...others];
}

/** Recently sold listings for a title, to check the resale estimate. */
export function soldLink(title, platform = "ebay") {
  switch (platform) {
    case "mercari":
      return `https://www.mercari.com/search/?keyword=${q(title)}&status=sold_out`;
    case "poshmark":
      return `https://poshmark.com/search?query=${q(title)}&availability=sold_out`;
    case "facebook":
    case "local":
      return SOURCE_SEARCH.facebook(title);
    default:
      return `https://www.ebay.com/sch/i.html?_nkw=${q(title)}&LH_Sold=1&LH_Complete=1`;
  }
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
