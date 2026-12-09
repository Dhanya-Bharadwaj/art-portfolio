import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { accountsReady, currentToken, logInWithEmail, refreshAccount, resendVerification, sendPasswordReset, signInWithGoogle, signOutGoogle, signUpWithEmail, watchAccount } from "./google";

// Log in / sign up / log out for customers, so they can see "My orders".
// Accounts only switch on once the VITE_FIREBASE_* values are set (see .env.example). Until then the
// site works exactly as before and orders can still be followed with the order number.
const AccountContext = createContext(null);
export const useAccount = () => useContext(AccountContext);

const HINT = "shop-has-account"; // remembers "this browser was logged in", so Firebase is only downloaded when needed
const hasHint = () => {
  try { return localStorage.getItem(HINT) === "1"; } catch { return false; }
};
const setHint = (on) => {
  try { on ? localStorage.setItem(HINT, "1") : localStorage.removeItem(HINT); } catch { /* private mode: skip */ }
};

const PROBLEMS = {
  "auth/email-already-in-use": "That email already has an account. Try logging in instead.",
  "auth/invalid-email": "That email address doesn't look right.",
  "auth/weak-password": "Please choose a password with at least 6 characters.",
  "auth/invalid-credential": "The email or password isn't right.",
  "auth/wrong-password": "The email or password isn't right.",
  "auth/user-not-found": "The email or password isn't right.",
  "auth/missing-password": "Please enter your password.",
  "auth/too-many-requests": "Too many tries. Please wait a few minutes and try again.",
  "auth/network-request-failed": "Couldn't reach the sign-in service. Please check your connection.",
  "auth/popup-closed-by-user": "The Google window was closed before signing in.",
  "auth/cancelled-popup-request": "The Google window was closed before signing in.",
  "auth/popup-blocked": "Your browser blocked the Google window. Allow pop-ups for this site and try again.",
  "auth/unauthorized-domain": "This website isn't allowed to use sign-in yet. You can still follow an order with its number.",
  "auth/operation-not-allowed": "This way of signing in isn't switched on yet.",
  "missing-name": "Please tell me your name.",
};
export const accountProblem = (e) => PROBLEMS[e?.code] || "Something went wrong. Please try again.";

export function AccountProvider({ children }) {
  const [user, setUser] = useState(null); // { uid, name, email, emailVerified } or null
  const [checking, setChecking] = useState(accountsReady && hasHint()); // true while we find out if someone is still logged in
  const watching = useRef(false);

  const watch = useCallback(() => {
    if (!accountsReady || watching.current) return;
    watching.current = true;
    watchAccount((u) => {
      setUser(u);
      setChecking(false);
      setHint(!!u);
    }).catch(() => {
      watching.current = false;
      setChecking(false);
    });
  }, []);

  useEffect(() => { if (hasHint()) watch(); }, [watch]);

  const value = useMemo(
    () => ({
      available: accountsReady,
      user,
      checking,
      watch,
      signUp: async (name, email, password) => { watch(); setUser(await signUpWithEmail(name, email, password)); },
      logIn: async (email, password) => { watch(); setUser(await logInWithEmail(email, password)); },
      google: async () => { watch(); await signInWithGoogle(); },
      logOut: async () => { await signOutGoogle(); setUser(null); setHint(false); },
      reset: (email) => sendPasswordReset(email),
      resend: () => resendVerification(),
      refresh: async () => { const u = await refreshAccount(); setUser(u); return u; },
      token: async () => (user ? currentToken() : null),
    }),
    [user, checking, watch],
  );

  return <AccountContext.Provider value={value}>{children}</AccountContext.Provider>;
}
