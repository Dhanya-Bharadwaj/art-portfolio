import { createContext, useCallback, useContext, useEffect, useState } from "react";

// Opens and closes the "Your orders" screen from anywhere (nav button, footer, the thank-you screen, email links).
const OrdersContext = createContext(null);
export const useOrders = () => useContext(OrdersContext);

export function OrdersProvider({ children }) {
  const [view, setView] = useState(null); // null = closed, otherwise { tab, orderId, contact, auto }

  const openOrders = useCallback(
    (options = {}) => setView({ tab: options.tab || "mine", orderId: options.orderId || "", contact: options.contact || "", auto: !!options.auto }),
    [],
  );
  const closeOrders = useCallback(() => setView(null), []);

  // Links such as  /#orders  and  /#track=ORD-1A2B3C4D  (used in the footer and in the emails customers get)
  useEffect(() => {
    const fromLink = () => {
      const hash = decodeURIComponent(window.location.hash);
      if (hash !== "#orders" && hash !== "#track" && !hash.startsWith("#track=")) return;
      openOrders({ tab: hash === "#orders" ? "mine" : "track", orderId: hash.startsWith("#track=") ? hash.slice(7).trim() : "" });
      window.history.replaceState(null, "", window.location.pathname + window.location.search);
    };
    fromLink();
    window.addEventListener("hashchange", fromLink);
    return () => window.removeEventListener("hashchange", fromLink);
  }, [openOrders]);

  return <OrdersContext.Provider value={{ view, openOrders, closeOrders }}>{children}</OrdersContext.Provider>;
}
