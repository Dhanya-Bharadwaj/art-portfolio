// All shop data (names, prices, image links) comes from the backend, which reads ONE file:
// backend/data/artworks.json  (or Firestore once you switch it on).
// Trailing slashes are removed so "https://api.example.com/" and "https://api.example.com" both work.
const BASE = (import.meta.env.VITE_API_URL || "").trim().replace(/\/+$/, "");

export const DEFAULT_SHOP = { currency: "INR", shipping_fee: 150, home_state: "Karnataka", shipping_fee_other: 350, free_shipping_over: 0, payment_mode: "demo", razorpay_key_id: "" };

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...options.headers },
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = typeof data.detail === "string" ? data.detail : "Something went wrong. Please check your details and try again.";
    throw new Error(detail);
  }
  return data;
}

export const getArtworks = () => request("/api/artworks");
export const getShopConfig = () => request("/api/config").catch(() => DEFAULT_SHOP);
// token = the login token of a signed-in customer (optional). It links the order to their account.
export const createOrder = (payload, token) =>
  request("/api/orders", { method: "POST", body: JSON.stringify(payload), headers: token ? { Authorization: `Bearer ${token}` } : {} });
export const verifyOrder = (payload) => request("/api/orders/verify", { method: "POST", body: JSON.stringify(payload) });
// Customer reviews: only approved ones come back. A new review may wait for the shop owner to approve it.
export const getReviews = () => request("/api/reviews");
export const sendReview = (payload) => request("/api/reviews", { method: "POST", body: JSON.stringify(payload) });
export const sendMessage = (payload) => request("/api/contact", { method: "POST", body: JSON.stringify(payload) });

// Following orders: with the order number + the email or phone used, or as a logged-in customer
export const trackOrder = (payload) => request("/api/orders/track", { method: "POST", body: JSON.stringify(payload) });
// Finding orders without the order number: a 6-digit code is emailed to the address on the order, then entered here
export const startLookup = (contact) => request("/api/orders/lookup/start", { method: "POST", body: JSON.stringify({ contact }) });
export const verifyLookup = (contact, code) => request("/api/orders/lookup/verify", { method: "POST", body: JSON.stringify({ contact, code }) });
// A logged-in customer adds a guest order to their account
export const claimOrder = (token, payload) =>
  request("/api/my/claim", { method: "POST", body: JSON.stringify(payload), headers: { Authorization: `Bearer ${token}` } });
export const getMyOrders = (token) => request("/api/my/orders", { headers: { Authorization: `Bearer ${token}` } });

// Address helpers for checkout (the server asks free public services, so these may come back "not found")
export const lookupPincode = (pin) => request(`/api/pincode/${encodeURIComponent(pin)}`);
export const reverseGeocode = (lat, lon) => request(`/api/reverse-geocode?lat=${lat}&lon=${lon}`);

// Quietly tells the shop that someone opened a piece or added it to the cart (this feeds "Best sellers").
// Each person is counted once per visit for each piece, and a failure is never shown to anyone.
export function trackEvent(id, event) {
  try {
    const key = `seen-${event}-${id}`;
    if (sessionStorage.getItem(key)) return;
    sessionStorage.setItem(key, "1");
  } catch { /* storage unavailable: just send it */ }
  fetch(`${BASE}/api/track`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id, event }),
    keepalive: true,
  }).catch(() => {});
}

export function loadRazorpay() {
  return new Promise((resolve) => {
    if (window.Razorpay) return resolve(true);
    const s = document.createElement("script");
    s.src = "https://checkout.razorpay.com/v1/checkout.js";
    s.onload = () => resolve(true);
    s.onerror = () => resolve(false);
    document.body.appendChild(s);
  });
}
