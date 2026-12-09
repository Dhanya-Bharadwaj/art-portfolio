import { createContext, useCallback, useContext, useEffect, useState } from "react";

// Opens and closes the "Your orders" screen from anywhere (nav button, footer, the thank-you screen, email links).
const OrdersContext = createContext(null);
export const useOrders = () => useContext(OrdersContext);

export function OrdersProvider({ children }) {
  const [view, setView] = useState(null); // null = closed, otherwise { tab, orderId, contact, auto }

  const openOrders = useCallback(
<<<<<<< HEAD
    (options = {}) => setView({ tab: options.tab || "mine", orderId: options.orderId || "", contact: options.contact || "", key: options.key || "", auto: !!options.auto }),
=======
    (options = {}) => setView({ tab: options.tab || "mine", orderId: options.orderId || "", contact: options.contact || "", auto: !!options.auto }),
>>>>>>> f7866ef8217d960fb3f89bd5607f38363afa3416
    [],
  );
  const closeOrders = useCallback(() => setView(null), []);

<<<<<<< HEAD
  // Links such as  /#orders  and  /#track=ORD-1A2B3C4D&k=secret  (the footer, and the emails customers get).
  // The link in the confirmation email carries a secret, so it opens that one order with nothing to type.
  useEffect(() => {
    const fromLink = () => {
      const hash = decodeURIComponent(window.location.hash);
      const params = new URLSearchParams(hash.slice(1));
      if (hash === "#orders") openOrders({ tab: "mine" });
      else if (hash === "#track" || params.has("track")) {
        const orderId = (params.get("track") || "").trim();
        const key = params.get("k") || "";
        openOrders({ tab: "track", orderId, key, auto: !!(orderId && key) });
      } else return;
=======
  // Links such as  /#orders  and  /#track=ORD-1A2B3C4D  (used in the footer and in the emails customers get)
  useEffect(() => {
    const fromLink = () => {
      const hash = decodeURIComponent(window.location.hash);
      if (hash !== "#orders" && hash !== "#track" && !hash.startsWith("#track=")) return;
      openOrders({ tab: hash === "#orders" ? "mine" : "track", orderId: hash.startsWith("#track=") ? hash.slice(7).trim() : "" });
>>>>>>> f7866ef8217d960fb3f89bd5607f38363afa3416
      window.history.replaceState(null, "", window.location.pathname + window.location.search);
    };
    fromLink();
    window.addEventListener("hashchange", fromLink);
    return () => window.removeEventListener("hashchange", fromLink);
  }, [openOrders]);

  return <OrdersContext.Provider value={{ view, openOrders, closeOrders }}>{children}</OrdersContext.Provider>;
}
