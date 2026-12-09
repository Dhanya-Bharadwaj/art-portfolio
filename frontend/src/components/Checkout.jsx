import { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import { createOrder, loadRazorpay, lookupPincode, reverseGeocode, verifyOrder } from "../api";
import { artist } from "../config";
import { useCart } from "../cart";
import { useAccount } from "../account";
import { useOrders } from "../orders";
import { STATES, matchState, money } from "../format";

const EMPTY = { name: "", email: "", phone: "", address: "", city: "", state: "", pincode: "" };

const FIELDS = [
  ["name", "Full name", "name", "text", "wide"],
  ["email", "Email", "email", "email", ""],
  ["phone", "Phone", "tel", "tel", ""],
  ["pincode", "PIN code", "postal-code", "text", ""],
  ["state", "State", "address-level1", "text", ""],
  ["address", "Address", "street-address", "text", "wide"],
  ["city", "City", "address-level2", "text", "wide"],
];

// The last address used is kept on this device only, so the next order is one tap.
const SAVED_KEY = "shop-saved-details";
const readSaved = () => {
  try {
    const v = JSON.parse(localStorage.getItem(SAVED_KEY) || "null");
    return v && v.name && v.address && v.pincode ? { ...EMPTY, ...v } : null;
  } catch {
    return null;
  }
};
const writeSaved = (details) => { try { localStorage.setItem(SAVED_KEY, JSON.stringify(details)); } catch { /* private mode: skip */ } };
const clearSaved = () => { try { localStorage.removeItem(SAVED_KEY); } catch { /* nothing to clear */ } };

export default function Checkout() {
  const { lines, subtotal, shipping, shippingKnown, shipState, setShipState, total, freeShip, shop, clear, closeCheckout } = useCart();
  const { user, token } = useAccount();
  const { openOrders } = useOrders();
  const [form, setForm] = useState({ ...EMPTY, state: shipState, name: user?.name || "", email: user?.email || "" });
  const [step, setStep] = useState("details"); // details | demo | done
  const [order, setOrder] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [doneId, setDoneId] = useState("");
  const [saved, setSaved] = useState(readSaved); // an address remembered from an earlier order
  const [remember, setRemember] = useState(true);
  const [addressNote, setAddressNote] = useState(""); // small hint under the address helpers
  const [locating, setLocating] = useState(false);
  const lastPin = useRef(""); // the PIN code we already looked up, so we don't overwrite what someone then edits
  const m = (n) => money(n, shop.currency);

  // a complete PIN code fills in the city and state
  useEffect(() => {
    const pin = form.pincode.trim();
    if (!/^\d{6}$/.test(pin) || pin === lastPin.current) return undefined;
    lastPin.current = pin;
    let stale = false;
    setAddressNote("Looking up your PIN code…");
    lookupPincode(pin)
      .then((r) => {
        if (stale) return;
        if (!r.found) return setAddressNote("");
        const state = matchState(r.state);
        setForm((f) => ({ ...f, city: r.city || f.city, state: state || f.state }));
        if (state) setShipState(state);
        setAddressNote(`Filled in ${r.city || "your city"}${state ? `, ${state}` : ""}. Please check it.`);
      })
      .catch(() => !stale && setAddressNote(""));
    return () => { stale = true; };
  }, [form.pincode, setShipState]);

  const applySaved = () => {
    lastPin.current = saved.pincode;
    setForm({ ...EMPTY, ...saved });
    setShipState(saved.state);
    setSaved(null);
    setAddressNote("");
  };
  const forgetSaved = () => {
    clearSaved();
    setSaved(null);
  };

  // "Use my current location": the phone or laptop shares its position and the server turns it into an address
  const fillFromLocation = () => {
    if (!navigator.geolocation) return setAddressNote("This browser can't share its location. Please fill in the address by hand.");
    setLocating(true);
    setAddressNote("");
    navigator.geolocation.getCurrentPosition(
      async ({ coords }) => {
        try {
          const r = await reverseGeocode(coords.latitude, coords.longitude);
          if (!r.found) throw new Error("no address");
          const state = matchState(r.state);
          if (r.pincode) lastPin.current = r.pincode;
          setForm((f) => ({ ...f, address: r.address || f.address, city: r.city || f.city, state: state || f.state, pincode: r.pincode || f.pincode }));
          if (state) setShipState(state);
          setAddressNote("Filled in from your location. Please check it, and add your house or flat number.");
        } catch {
          setAddressNote("Couldn't turn your location into an address. Please fill it in by hand.");
        } finally {
          setLocating(false);
        }
      },
      () => {
        setLocating(false);
        setAddressNote("Couldn't get your location (it may be switched off or blocked). Please fill in the address by hand.");
      },
      { enableHighAccuracy: true, timeout: 10000 },
    );
  };

  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && closeCheckout();
    window.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [closeCheckout]);

  const update = (k) => (e) => {
    const value = e.target.value;
    setForm((f) => ({ ...f, [k]: value }));
    if (k === "state") setShipState(value); // the shipping charge follows the state
  };

  const finish = async (orderId, payload) => {
    setBusy(true);
    setError("");
    try {
      await verifyOrder({ order_id: orderId, ...payload });
      setDoneId(orderId);
      clear();
      setStep("done");
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const start = async () => {
    setError("");
    if (!form.state) return setError("Please choose your state so we can work out the shipping.");
    if (Object.values(form).some((v) => !v.trim())) return setError("Please fill in all the fields.");
    if (!/^\S+@\S+\.\S+$/.test(form.email)) return setError("That email doesn't look right.");
    if (remember) writeSaved(form);
    else clearSaved();
    setBusy(true);
    try {
      const o = await createOrder({ items: lines.map((l) => ({ id: l.art.id, qty: l.qty })), customer: form }, await token()); // a logged-in customer's order is linked to their account
      setOrder(o);
      if (o.mode === "demo") {
        setStep("demo");
        setBusy(false);
        return;
      }
      if (!(await loadRazorpay())) throw new Error("Couldn't load the payment window. Check your connection and try again.");
      const rz = new window.Razorpay({
        key: o.key_id,
        amount: o.amount,
        currency: o.currency,
        order_id: o.gateway_order_id,
        name: artist.name,
        description: `Order ${o.order_id}`,
        prefill: { name: form.name, email: form.email, contact: form.phone },
        theme: { color: "#CDBEF5" },
        handler: (r) => finish(o.order_id, { razorpay_payment_id: r.razorpay_payment_id, razorpay_signature: r.razorpay_signature }),
        modal: { ondismiss: () => setBusy(false) },
      });
      rz.on("payment.failed", () => {
        setError("The payment didn't go through. Please try again or use another method.");
        setBusy(false);
      });
      rz.open();
    } catch (e) {
      setError(e.message);
      setBusy(false);
    }
  };

  return (
    <motion.div className="co" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} role="dialog" aria-modal="true" aria-label="Checkout">
      <motion.div className="co-card" initial={{ y: 40, opacity: 0 }} animate={{ y: 0, opacity: 1 }} exit={{ y: 40, opacity: 0 }} transition={{ type: "spring", damping: 24, stiffness: 240 }}>
        {step === "done" ? (
          <div className="done-panel">
            <motion.div className="done-mark" initial={{ scale: 0 }} animate={{ scale: 1 }} transition={{ type: "spring", stiffness: 300, damping: 12, delay: 0.1 }} aria-hidden="true">
              <svg width="42" height="42" viewBox="0 0 24 24" fill="none" stroke="#2f2a4a" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>
            </motion.div>
            <h2>Thank you!</h2>
<<<<<<< HEAD
            <p>Your order is confirmed. I've emailed the details to {form.email}, and I'll write again when it ships. If you can't see the email, please check your spam folder.</p>
            <div className="order-id-box">
              <small>Your order number</small>
              <strong>{doneId}</strong>
            </div>
            <p className="order-id-note">Please take a screenshot of this order number. You can also find your orders later with just your email or phone number.</p>
            <p>Expected delivery is about 15 days from today.</p>
=======
            <p>Your order <strong>{doneId}</strong> is confirmed. I've emailed the details to {form.email}, and I'll write again when it ships.</p>
            <p>Expected delivery is about 15 days from today. You can follow your order any time with its number.</p>
>>>>>>> f7866ef8217d960fb3f89bd5607f38363afa3416
            <div className="btn-row done-actions">
              <button className="btn" onClick={() => { closeCheckout(); openOrders({ tab: "track", orderId: doneId, contact: form.email, auto: true }); }}>Track this order</button>
              <button className="btn ghost" onClick={closeCheckout}>Back to the gallery</button>
            </div>
          </div>
        ) : (
          <>
            <header className="co-head">
              <h2>Checkout</h2>
              <button className="icon-btn" onClick={closeCheckout} disabled={busy}>Close</button>
            </header>

            {lines.length === 0 ? (
              <p className="empty">Your cart is empty.</p>
            ) : (
              <>
              <div className="co-body">
                <section className="co-main">
                  {step === "details" ? (
                    <>
                      <h3>Delivery details</h3>
                      {saved && (
                        <div className="saved-card">
                          <div className="saved-text">
                            <strong>{saved.name}</strong>
                            <span>{saved.address}, {saved.city}, {saved.state} {saved.pincode}</span>
                          </div>
                          <div className="saved-actions">
                            <button type="button" className="btn" onClick={applySaved}>Use this address</button>
                            <button type="button" className="link-btn" onClick={forgetSaved}>Forget it</button>
                          </div>
                        </div>
                      )}
                      <button type="button" className="btn ghost small" onClick={fillFromLocation} disabled={locating}>
                        {locating ? "Finding you…" : "Use my current location"}
                      </button>
                      {addressNote && <p className="field-note" role="status">{addressNote}</p>}
                      <div className="fields">
                        {FIELDS.map(([key, label, auto, type, span]) => (
                          <label key={key} className={span}>
                            {label}
                            {key === "state" ? (
                              <select value={form.state} onChange={update("state")} autoComplete={auto}>
                                <option value="">Select your state</option>
                                {STATES.map((s) => <option key={s} value={s}>{s}</option>)}
                              </select>
                            ) : (
                              <input value={form[key]} onChange={update(key)} autoComplete={auto} type={type} inputMode={key === "pincode" ? "numeric" : undefined} maxLength={key === "address" ? 300 : 80} />
                            )}
                          </label>
                        ))}
                      </div>
                      <label className="remember">
                        <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} />
                        Remember these details on this device for next time
                      </label>
                      <p className="legal-note">
                        By paying you agree to the <a href="/terms.html" target="_blank" rel="noreferrer">terms</a> and the{" "}
                        <a href="/refund-policy.html" target="_blank" rel="noreferrer">cancellation and refund policy</a>.
                        Payments are handled securely by Razorpay.
                      </p>
                    </>
                  ) : (
                    <div className="demo-box">
                      <h3>Demo payment</h3>
                      <p>The shop is in demo mode, so no real money is charged. Switch on Razorpay to take real payments.</p>
                      <button className="btn" disabled={busy} onClick={() => finish(order.order_id, {})}>
                        {busy ? "Confirming…" : "Complete demo payment"}
                      </button>
                    </div>
                  )}
                  <p className="form-error" role="alert">{error}</p>
                </section>

                <aside className="co-summary">
                  <h3>Order summary</h3>
                  <ul>
                    {lines.map(({ art, qty }) => (
                      <li key={art.id}><span>{art.title}{qty > 1 ? ` × ${qty}` : ""}</span><span>{m(art.price * qty)}</span></li>
                    ))}
                  </ul>
                  <dl className="totals">
                    <div><dt>Subtotal</dt><dd>{m(subtotal)}</dd></div>
                    <div><dt>Shipping</dt><dd>{freeShip ? "Free" : shippingKnown ? m(shipping) : "Choose your state"}</dd></div>
                    <div className="grand"><dt>Total</dt><dd>{shippingKnown ? m(total) : `${m(subtotal)} + shipping`}</dd></div>
                  </dl>
                  {!freeShip && (
                    <p className="ship-note">
                      Shipping is {m(shop.shipping_fee)} within {shop.home_state ?? "Karnataka"} and {m(shop.shipping_fee_other ?? 350)} to other states.
                    </p>
                  )}
                  {step === "details" && (
                    <button className="btn wide" onClick={start} disabled={busy}>
                      {busy ? "Please wait…" : shippingKnown ? `Pay ${m(total)}` : "Pay now"}
                    </button>
                  )}
                </aside>
              </div>
              {step === "details" && (
                <div className="co-paybar">
                  <div><small>{shippingKnown ? "Total" : "Subtotal"}</small><strong>{m(shippingKnown ? total : subtotal)}</strong></div>
                  <button className="btn" onClick={start} disabled={busy}>{busy ? "Please wait…" : "Pay now"}</button>
                </div>
              )}
              </>
            )}
          </>
        )}
      </motion.div>
    </motion.div>
  );
}
