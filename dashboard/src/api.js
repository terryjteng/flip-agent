// Calls to the flip-agent API (src/flip_agent/web.py), plus CSV import parsing.

async function call(path, options) {
  let res;
  try {
    res = await fetch(path, options);
  } catch {
    throw new Error("Couldn't reach the flip-agent API. Check your connection and try again.");
  }
  if (res.status === 401) throw new Error("Your sign-in expired. Reload the page and enter the password.");
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.error || `The API returned an error (${res.status}).`);
  return body;
}

export const getStatus = () => call("/api/status");

/** Live search. ``opts`` holds q, sources (array), max_price, condition and targets. */
export function scan(opts) {
  const params = new URLSearchParams();
  for (const [k, v] of Object.entries(opts)) {
    if (v === "" || v == null || (Array.isArray(v) && !v.length)) continue;
    params.set(k, Array.isArray(v) ? v.join(",") : v);
  }
  return call(`/api/scan?${params}`);
}

/** Price items you found yourself (Temu links, a wholesale price list). */
export function evaluateItems(items, targets, source) {
  return call("/api/evaluate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ items, source, ...targets }),
  });
}

// ─────────────────────────────────────────────────────────────────────────────
// CSV
// ─────────────────────────────────────────────────────────────────────────────

/** Parse CSV text into rows of cells (handles quotes, "" escapes and CRLF). */
export function parseCsv(text) {
  const rows = [];
  let row = [];
  let cell = "";
  let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (quoted) {
      if (ch === '"' && text[i + 1] === '"') {
        cell += '"';
        i++;
      } else if (ch === '"') quoted = false;
      else cell += ch;
    } else if (ch === '"') quoted = true;
    else if (ch === ",") {
      row.push(cell);
      cell = "";
    } else if (ch === "\n" || ch === "\r") {
      if (ch === "\r" && text[i + 1] === "\n") i++;
      row.push(cell);
      rows.push(row);
      row = [];
      cell = "";
    } else cell += ch;
  }
  if (cell || row.length) {
    row.push(cell);
    rows.push(row);
  }
  return rows.filter((r) => r.some((c) => c.trim()));
}

// Accepted header names for each field, so supplier sheets work as exported.
const COLUMNS = {
  title: ["title", "name", "product", "product name", "item", "description"],
  price: ["price", "unit price", "unit cost", "cost", "unit_cost", "unit_price", "price per unit"],
  quantity: ["quantity", "qty", "moq", "min order", "minimum order", "units", "pcs"],
  url: ["url", "link", "product url", "product link"],
  image_url: ["image_url", "image", "image url", "photo", "picture"],
  shipping_in: ["shipping_in", "shipping", "shipping per unit", "freight per unit"],
  condition: ["condition"],
};

/** Turn a supplier CSV into items for evaluateItems. Throws with a readable
 * message when the title or price column can't be found. */
export function itemsFromCsv(text) {
  const [header, ...rows] = parseCsv(text.replace(/^\uFEFF/, ""));
  if (!header) throw new Error("That CSV is empty.");
  const names = header.map((h) => h.trim().toLowerCase());
  const index = Object.fromEntries(
    Object.entries(COLUMNS).map(([field, aliases]) => [field, names.findIndex((n) => aliases.includes(n))])
  );
  if (index.title < 0 || index.price < 0) {
    throw new Error(`The CSV needs a title column and a price column. Found: ${header.join(", ")}`);
  }
  const money = (s) => Number(String(s || "").replace(/[^0-9.]/g, ""));
  return rows
    .map((r) => {
      const get = (f) => (index[f] >= 0 ? (r[index[f]] || "").trim() : "");
      return {
        title: get("title"),
        price: money(get("price")),
        quantity: Math.max(1, Math.round(money(get("quantity")) || 1)),
        url: get("url"),
        image_url: get("image_url"),
        shipping_in: money(get("shipping_in")) || 0,
        condition: get("condition").toLowerCase().startsWith("used") ? "used" : "new",
      };
    })
    .filter((it) => it.title && it.price > 0);
}

/** Guess a product title from a Temu or AliExpress link's URL slug. */
export function titleFromUrl(url) {
  try {
    const path = decodeURIComponent(new URL(url).pathname);
    const slug = path.split("/").filter(Boolean).pop() || "";
    return slug
      .replace(/\.html?$/, "")
      .replace(/-g-\d+$/, "") // Temu: ...-g-601099512345678
      .replace(/^\d+$/, "")
      .replace(/[-_]+/g, " ")
      .replace(/\s+/g, " ")
      .trim()
      .replace(/\b\w/g, (c) => c.toUpperCase());
  } catch {
    return "";
  }
}

export function sourceFromUrl(url) {
  try {
    const host = new URL(url).hostname;
    return ["temu", "aliexpress", "alibaba", "dhgate", "amazon", "walmart", "ebay"].find((s) => host.includes(s)) || "import";
  } catch {
    return "import";
  }
}
