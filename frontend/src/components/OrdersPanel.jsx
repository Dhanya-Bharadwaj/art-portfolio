import { useCallback, useEffect, useState } from "react";
import { motion } from "framer-motion";
<<<<<<< HEAD
import { claimOrder, getMyOrders, startLookup, trackOrder, verifyLookup } from "../api";
=======
import { getMyOrders, trackOrder } from "../api";
>>>>>>> f7866ef8217d960fb3f89bd5607f38363afa3416
import { accountProblem, useAccount } from "../account";
import { useOrders } from "../orders";
import OrderCard from "./OrderCard";

// ---------- log in / sign up / reset ----------
function AuthForm() {
  const { google, logIn, signUp, reset } = useAccount();
  const [mode, setMode] = useState("login"); // login | signup | reset
  const [f, setF] = useState({ name: "", email: "", password: "" });
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const [info, setInfo] = useState("");
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const run = async (job) => {
    setProblem("");
    setInfo("");
    setBusy(true);
    try {
      await job();
    } catch (e) {
      setProblem(accountProblem(e));
    } finally {
      setBusy(false);
    }
  };
  const submit = () =>
    run(async () => {
      if (mode === "signup" && !f.name.trim()) throw { code: "missing-name" };
      if (!/^\S+@\S+\.\S+$/.test(f.email)) throw { code: "auth/invalid-email" };
      if (mode === "reset") {
        await reset(f.email);
        setInfo("If that email has an account, a reset link is on its way. Please check your inbox and spam folder.");
        return;
      }
      if (!f.password) throw { code: "auth/missing-password" };
      if (mode === "signup") await signUp(f.name.trim(), f.email, f.password);
      else await logIn(f.email, f.password);
    });
  const go = (next) => { setMode(next); setProblem(""); setInfo(""); };
  const onEnter = (e) => e.key === "Enter" && submit();

  const title = { login: "Log in", signup: "Create your account", reset: "Reset your password" }[mode];
  const lead = {
    login: "Log in to see all your orders in one place, including finished ones.",
    signup: "Make an account to keep every order in one place. Orders you placed before with the same email will show up too.",
    reset: "Enter your email and I'll send you a link to choose a new password.",
  }[mode];

  return (
    <div className="auth-box">
      <h3>{title}</h3>
      <p className="auth-lead">{lead}</p>

      {mode !== "reset" && (
        <>
          <button className="btn ghost wide" onClick={() => run(google)} disabled={busy}>Continue with Google</button>
          <p className="auth-or"><span>or use your email</span></p>
        </>
      )}

      <div className="fields" onKeyDown={onEnter}>
        {mode === "signup" && <label className="wide">Your name<input value={f.name} onChange={set("name")} autoComplete="name" maxLength={80} /></label>}
        <label className="wide">Email<input type="email" value={f.email} onChange={set("email")} autoComplete="email" maxLength={120} /></label>
        {mode !== "reset" && (
          <label className="wide">
            Password
            <input type="password" value={f.password} onChange={set("password")} autoComplete={mode === "signup" ? "new-password" : "current-password"} maxLength={100} />
          </label>
        )}
      </div>

      <button className="btn wide auth-submit" onClick={submit} disabled={busy}>
        {busy ? "Please wait…" : { login: "Log in", signup: "Create account", reset: "Send reset link" }[mode]}
      </button>
      <p className={problem ? "form-error" : "auth-info"} role="status">{problem || info}</p>

      <p className="auth-links">
        {mode === "login" && (
          <>
            <button className="link-btn" onClick={() => go("signup")}>New here? Create an account</button>
            <button className="link-btn" onClick={() => go("reset")}>Forgot your password?</button>
          </>
        )}
        {mode === "signup" && <button className="link-btn" onClick={() => go("login")}>Already have an account? Log in</button>}
        {mode === "reset" && <button className="link-btn" onClick={() => go("login")}>Back to log in</button>}
      </p>
    </div>
  );
}

// ---------- My orders ----------
function MyOrders({ onTrack }) {
  const { user, checking, token, logOut, resend, refresh } = useAccount();
  const [orders, setOrders] = useState(null); // null while loading
  const [problem, setProblem] = useState("");
  const [note, setNote] = useState("");

  const load = useCallback(async () => {
    setProblem("");
    try {
      setOrders((await getMyOrders(await token())).orders);
    } catch (e) {
      setProblem(e.message);
      setOrders([]);
    }
  }, [token]);

  useEffect(() => {
    if (user) load();
    else setOrders(null);
    // load again only when a different person logs in
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.uid]);

  if (checking) return <p className="ord-empty">One moment…</p>;
  if (!user) return <AuthForm />;

  const verified = async () => {
    setNote("");
    const u = await refresh().catch(() => null);
    if (u?.emailVerified) load();
    else setNote("Not verified yet. Please open the link in the email I sent, then try again.");
  };

  return (
    <div>
      <div className="ord-who">
        <span>Signed in as <strong>{user.email}</strong></span>
        <button className="link-btn" onClick={logOut}>Log out</button>
      </div>

      {!user.emailVerified && (
        <div className="ord-verify">
          <p>Please confirm your email so orders you placed earlier with this address show up here. I sent you a link.</p>
          <div className="ord-verify-actions">
            <button className="btn ghost small" onClick={verified}>I've confirmed it</button>
            <button className="link-btn" onClick={() => resend().then(() => setNote("Sent again. Please check your inbox and spam folder.")).catch(() => setNote("Couldn't send it just now. Please try again in a minute."))}>Send the link again</button>
          </div>
          {note && <p className="auth-info" role="status">{note}</p>}
        </div>
      )}

      {problem && <p className="form-error" role="status">{problem}</p>}
      {orders === null && !problem && <p className="ord-empty">Loading your orders…</p>}
      {orders && orders.length === 0 && !problem && (
        <p className="ord-empty">
          You haven't placed an order yet. When you do, it will show up here, and stay here after it arrives.
          Placed one without logging in? <button className="link-btn" onClick={onTrack}>Track it with its order number</button>.
        </p>
      )}
      {orders && orders.map((o) => <OrderCard key={o.order_id} order={o} />)}
    </div>
  );
}

<<<<<<< HEAD
// ---------- find an order: with the number, or with just an email or phone and an emailed code ----------
function TrackForm({ start, onAccount }) {
  const { user, available, token } = useAccount();
  const [contact, setContact] = useState(start.contact);
  const [orderId, setOrderId] = useState(start.orderId);
  const [step, setStep] = useState("form"); // form -> code -> results
  const [orders, setOrders] = useState([]);
  const [code, setCode] = useState("");
  const [sentTo, setSentTo] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const [wait, setWait] = useState(0); // seconds until a new code can be asked for
  const [added, setAdded] = useState({}); // orders already added to the logged-in account

  useEffect(() => {
    if (wait <= 0) return undefined;
    const t = setTimeout(() => setWait(wait - 1), 1000);
    return () => clearTimeout(t);
  }, [wait]);

  const guard = async (job) => {
    setProblem("");
    setBusy(true);
    try {
      await job();
    } catch (e) {
=======
// ---------- follow an order with its number ----------
function TrackForm({ start }) {
  const [orderId, setOrderId] = useState(start.orderId);
  const [contact, setContact] = useState(start.contact);
  const [order, setOrder] = useState(null);
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);

  const look = async (id, who) => {
    setProblem("");
    if (!id.trim() || !who.trim()) return setProblem("Please enter your order number, and the email or phone number you used.");
    setBusy(true);
    try {
      setOrder(await trackOrder({ order_id: id.trim(), contact: who.trim() }));
    } catch (e) {
      setOrder(null);
>>>>>>> f7866ef8217d960fb3f89bd5607f38363afa3416
      setProblem(e.message);
    } finally {
      setBusy(false);
    }
  };

<<<<<<< HEAD
  // with the order number: no code needed
  const byNumber = (id, who, key) =>
    guard(async () => {
      const order = await trackOrder({ order_id: id.trim(), ...(key ? { key } : { contact: who.trim() }) });
      setOrders([order]);
      setStep("results");
    });
  // without it: a code goes to the email on the order
  const sendCode = () =>
    guard(async () => {
      const r = await startLookup(contact.trim());
      setSentTo(r.sent_to);
      setCode("");
      setStep("code");
      setWait(45);
    });
  const check = () =>
    guard(async () => {
      const r = await verifyLookup(contact.trim(), code.trim());
      setOrders(r.orders);
      setStep("results");
    });
  const find = () => {
    if (!contact.trim()) return setProblem("Please enter the email address or the phone number you ordered with.");
    return orderId.trim() ? byNumber(orderId, contact) : sendCode();
  };
  const addToAccount = (o) =>
    guard(async () => {
      const proof = start.key && start.orderId === o.order_id ? { key: start.key } : { contact: contact.trim() };
      await claimOrder(await token(), { order_id: o.order_id, ...proof });
      setAdded((a) => ({ ...a, [o.order_id]: true }));
    });

  // opened from the thank-you screen or from the link in the confirmation email: show the order straight away
  useEffect(() => {
    if (!start.auto || !start.orderId) return;
    if (start.key) byNumber(start.orderId, "", start.key);
    else if (start.contact) byNumber(start.orderId, start.contact);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (step === "code") {
    return (
      <div>
        <p className="auth-lead">
          If I find orders for {sentTo || "that phone number"}, I've emailed a 6-digit code {sentTo ? `to ${sentTo}` : "to the email address used on the order"}.
          It works for 10 minutes. Please check your spam folder too.
        </p>
        <div className="fields" onKeyDown={(e) => e.key === "Enter" && check()}>
          <label className="wide">Your code<input className="code-input" inputMode="numeric" autoComplete="one-time-code" maxLength={8} value={code} onChange={(e) => setCode(e.target.value)} /></label>
        </div>
        <button className="btn wide auth-submit" onClick={check} disabled={busy}>{busy ? "Checking…" : "Show my orders"}</button>
        <p className="form-error" role="status">{problem}</p>
        <p className="auth-links">
          <button className="link-btn" onClick={sendCode} disabled={busy || wait > 0}>{wait > 0 ? `Send a new code in ${wait}s` : "Send a new code"}</button>
          <button className="link-btn" onClick={() => { setStep("form"); setProblem(""); }}>Use a different email or phone</button>
        </p>
      </div>
    );
  }

  if (step === "results") {
    return (
      <div>
        <div className="ord-who">
          <span>{orders.length === 1 ? "Here is your order" : `Found ${orders.length} orders`}</span>
          <button className="link-btn" onClick={() => { setStep("form"); setOrders([]); setProblem(""); }}>Search again</button>
        </div>
        {problem && <p className="form-error" role="status">{problem}</p>}
        {orders.length === 0 && <p className="ord-empty">There are no orders to show.</p>}
        {orders.map((o) => (
          <div key={o.order_id}>
            <OrderCard order={o} />
            {user && (added[o.order_id]
              ? <p className="auth-info">Added to your account.</p>
              : <button className="link-btn add-to-account" onClick={() => addToAccount(o)} disabled={busy}>Add this order to my account</button>)}
          </div>
        ))}
        {!user && available && (
          <p className="ord-tip">
            Want to see all your orders without a code each time?{" "}
            <button className="link-btn" onClick={onAccount}>Log in or create an account</button> with the same email you ordered with.
          </p>
        )}
      </div>
    );
  }

  return (
    <div>
      <p className="auth-lead">
        Enter the email or phone number you ordered with. I'll email a 6-digit code to the address on the order, so only you can see your orders.
        All your orders show up together.
      </p>
      <div className="fields" onKeyDown={(e) => e.key === "Enter" && find()}>
        <label className="wide">Email or phone number<input value={contact} onChange={(e) => setContact(e.target.value)} autoComplete="off" maxLength={120} /></label>
        <label className="wide">
          <span>Order number <span className="optional">(optional)</span></span>
          <input value={orderId} onChange={(e) => setOrderId(e.target.value)} placeholder="ORD-1A2B3C4D" autoComplete="off" maxLength={40} />
        </label>
      </div>
      <p className="ord-tip">Have your order number? Add it and that order opens straight away, with no code.</p>
      <button className="btn wide auth-submit" onClick={find} disabled={busy}>{busy ? "Please wait…" : orderId.trim() ? "Find my order" : "Email me a code"}</button>
      <p className="form-error" role="status">{problem}</p>
      <p className="ord-tip">Tip: when you order, take a screenshot of your order number. It is also in the email I send you.</p>
=======
  // straight after paying, the thank-you screen opens this with everything filled in
  useEffect(() => {
    if (start.auto && start.orderId && start.contact) look(start.orderId, start.contact);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div>
      <p className="auth-lead">Enter the order number from your confirmation email, and the email address or phone number you ordered with. No account needed.</p>
      <div className="fields" onKeyDown={(e) => e.key === "Enter" && look(orderId, contact)}>
        <label className="wide">Order number<input value={orderId} onChange={(e) => setOrderId(e.target.value)} placeholder="ORD-1A2B3C4D" autoComplete="off" maxLength={40} /></label>
        <label className="wide">Email or phone number<input value={contact} onChange={(e) => setContact(e.target.value)} autoComplete="off" maxLength={120} /></label>
      </div>
      <button className="btn wide auth-submit" onClick={() => look(orderId, contact)} disabled={busy}>{busy ? "Looking…" : "Find my order"}</button>
      <p className="form-error" role="status">{problem}</p>
      {order && <OrderCard order={order} />}
>>>>>>> f7866ef8217d960fb3f89bd5607f38363afa3416
    </div>
  );
}

// ---------- the screen ----------
export default function OrdersPanel() {
  const { view, closeOrders } = useOrders();
  const { available, watch } = useAccount();
  const [start] = useState(view); // kept here, because "view" becomes empty the moment the screen starts closing
  const [tab, setTab] = useState(available ? start.tab : "track");

  useEffect(() => { watch(); }, [watch]); // start checking who is logged in (downloads Firebase only now)
  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && closeOrders();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [closeOrders]);

  return (
    <motion.div className="ord" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} role="dialog" aria-modal="true" aria-label="Your orders">
      <motion.div className="ord-card" initial={{ y: 40, opacity: 0 }} animate={{ y: 0, opacity: 1 }} exit={{ y: 40, opacity: 0 }} transition={{ type: "spring", damping: 24, stiffness: 240 }}>
        <header className="ord-head">
          <h2>Your orders</h2>
          <button className="icon-btn" onClick={closeOrders}>Close</button>
        </header>

        <div className="ord-tabs" role="tablist">
          {available && <button role="tab" aria-selected={tab === "mine"} className={tab === "mine" ? "on" : ""} onClick={() => setTab("mine")}>My orders</button>}
<<<<<<< HEAD
          <button role="tab" aria-selected={tab === "track"} className={tab === "track" ? "on" : ""} onClick={() => setTab("track")}>Find an order</button>
        </div>

        <div className="ord-body">
          {tab === "mine" && available ? <MyOrders onTrack={() => setTab("track")} /> : <TrackForm start={start} onAccount={() => setTab("mine")} />}
=======
          <button role="tab" aria-selected={tab === "track"} className={tab === "track" ? "on" : ""} onClick={() => setTab("track")}>Track an order</button>
        </div>

        <div className="ord-body">
          {tab === "mine" && available ? <MyOrders onTrack={() => setTab("track")} /> : <TrackForm start={start} />}
>>>>>>> f7866ef8217d960fb3f89bd5607f38363afa3416
        </div>
      </motion.div>
    </motion.div>
  );
}
