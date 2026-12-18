export const hasPrice = (a) => typeof a.price === "number" && a.price > 0;

export const money = (n, currency = "INR") =>
  new Intl.NumberFormat("en-IN", { style: "currency", currency, maximumFractionDigits: 0 }).format(n);

export const priceLabel = (a, currency) => (hasPrice(a) ? money(a.price, currency) : "Price on request");

// The small label shown on a card. We never show how many are left, just that it is handmade.
export function stockNote(art) {
  if (art.stock <= 0) return "Sold";
  if (art.type === "Made to order") return "Made to order";
  if (art.type === "Print") return "Print";
  return "Handmade";
}

// "Table Stands · Handmade miniature"
export const metaLine = (a) =>
  [a.group && a.group !== a.title ? a.group : "", a.medium, a.year].filter(Boolean).join(" · ");

// [{ name, count, covers[], accent }] in the order categories first appear
export function categoriesOf(artworks) {
  const map = new Map();
  for (const a of [...artworks].sort((x, y) => x.order - y.order)) {
    if (!map.has(a.category)) map.set(a.category, { name: a.category, count: 0, covers: [], accent: a.accent });
    const c = map.get(a.category);
    c.count += 1;
    c.covers.push(coverOf(a));
  }
  return [...map.values()];
}

// one piece from every category first, then fill up, so the hero shows variety
export function pickFeatured(artworks, n) {
  const sorted = [...artworks].sort((x, y) => x.order - y.order);
  const seen = new Set();
  const picked = [];
  for (const a of sorted) if (!seen.has(a.category)) { seen.add(a.category); picked.push(a); }
  for (const a of sorted) if (picked.length < n && !picked.includes(a)) picked.push(a);
  return picked.slice(0, n);
}

export const STATES = [
  "Andaman and Nicobar Islands", "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chandigarh", "Chhattisgarh",
  "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jammu and Kashmir",
  "Jharkhand", "Karnataka", "Kerala", "Ladakh", "Lakshadweep", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya",
  "Mizoram", "Nagaland", "Odisha", "Puducherry", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura",
  "Uttar Pradesh", "Uttarakhand", "West Bengal",
];

// The home state (Karnataka) has one shipping rate and every other state has another.
// Returns null until a state has been chosen. The server works out the same number again when you pay.
export function shippingFor(shop, state, subtotal) {
  if (!state) return null;
  if (shop.free_shipping_over > 0 && subtotal >= shop.free_shipping_over) return 0;
  const home = (shop.home_state ?? "Karnataka").trim().toLowerCase();
  return state.trim().toLowerCase() === home ? shop.shipping_fee : (shop.shipping_fee_other ?? 350);
}

// ---------- photos ----------
// artworks.json lists every photo as { "desktop": "/art_images/desktop/...", "mobile": "/art_images/mobile/..." }.
// Phones (screens up to 700px wide) get the "mobile" file, everything bigger gets the "desktop" file.
export const PHONE_QUERY = "(max-width: 700px)";

// Accepts a { desktop, mobile } block (or, for old data, a plain text link) and always returns both links.
export function photo(entry) {
  if (!entry) return { desktop: "", mobile: "" };
  if (typeof entry === "string") return { desktop: entry, mobile: entry };
  const desktop = entry.desktop || entry.mobile || "";
  return { desktop, mobile: entry.mobile || desktop };
}
export const photosOf = (art) => (art.images?.length ? art.images : art.image ? [art.image] : []).map(photo);
export const coverOf = (art) => photosOf(art)[0] || photo(null);

// The link that fits THIS screen (used for preloading and small thumbnails).
export const isPhone = () => typeof window !== "undefined" && window.matchMedia(PHONE_QUERY).matches;
export const srcFor = (entry) => (isPhone() ? photo(entry).mobile : photo(entry).desktop);

// Turns the state name that India Post or OpenStreetMap gives us into one from our own list ("" if there is no match).
const STATE_ALIASES = {
  orissa: "Odisha",
  pondicherry: "Puducherry",
  uttaranchal: "Uttarakhand",
  "nct of delhi": "Delhi",
  "dadra and nagar haveli": "Dadra and Nagar Haveli and Daman and Diu",
  "daman and diu": "Dadra and Nagar Haveli and Daman and Diu",
};
export function matchState(name) {
  if (!name) return "";
  const key = name.replace(/&/g, "and").replace(/\s+/g, " ").trim().toLowerCase();
  return STATES.find((s) => s.toLowerCase() === key) || STATE_ALIASES[key] || "";
}

// "2026-12-21" -> "Mon, 21 Dec 2026"
export function formatDay(iso) {
  if (!iso) return "";
  const d = new Date(`${iso}T00:00:00`);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short", year: "numeric" });
}
// "2026-12-21T10:30:00+05:30" -> "21 Dec, 10:30 am"
export function formatMoment(iso) {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "" : d.toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
}

