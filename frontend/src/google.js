// "Continue with Google", used only by the Say hello form so a visitor's name and email are filled in for them.
// Google hands over a token that proves the email is real, and the server checks it.
//
// It stays switched off until the four VITE_FIREBASE_* values are set (see .env.example).
// The Firebase code is only downloaded when it is needed, so it adds nothing to the normal page load.
const config = {
  apiKey: import.meta.env.VITE_FIREBASE_API_KEY,
  authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
  projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID,
  appId: import.meta.env.VITE_FIREBASE_APP_ID,
};

export const googleSignInReady = Boolean(config.apiKey && config.authDomain && config.projectId && config.appId);

let loading;
function load() {
  if (!loading) {
    loading = Promise.all([import("firebase/app"), import("firebase/auth")])
      .then(([app, auth]) => {
        const instance = app.getApps().length ? app.getApp() : app.initializeApp(config);
        return { ...auth, auth: auth.getAuth(instance) };
      })
      .catch((e) => {
        loading = undefined; // let the next try start fresh
        throw e;
      });
  }
  return loading;
}

// Called when someone starts typing, so the sign-in window can open instantly when they press Send
// (browsers only allow that window straight after a tap).
export function preloadGoogleSignIn() {
  if (googleSignInReady) load().catch(() => {});
}

// Opens the Google window. Returns { name, email }.
export async function signInWithGoogle() {
  const g = await load();
  const result = await g.signInWithPopup(g.auth, new g.GoogleAuthProvider());
  return { name: result.user.displayName || "", email: result.user.email || "" };
}

// A fresh proof of who is signed in (Google's tokens last an hour), or null if nobody is.
export async function currentToken() {
  const g = await load();
  return g.auth.currentUser ? g.auth.currentUser.getIdToken() : null;
}

export async function signOutGoogle() {
  const g = await load();
  await g.signOut(g.auth);
}

// ---------------------------------------------------------------------------------------
// Accounts: log in, sign up, "My orders". Same Firebase set-up as above (Google + Email/Password).
// ---------------------------------------------------------------------------------------
export const accountsReady = googleSignInReady;

const person = (u) => (u ? { uid: u.uid, name: u.displayName || "", email: u.email || "", emailVerified: !!u.emailVerified } : null);

// Calls back when someone logs in or out (and once at the start). Returns a function that stops listening.
export async function watchAccount(callback) {
  const g = await load();
  return g.onAuthStateChanged(g.auth, (u) => callback(person(u)));
}

export async function signUpWithEmail(name, email, password) {
  const g = await load();
  const { user } = await g.createUserWithEmailAndPassword(g.auth, email, password);
  if (name) await g.updateProfile(user, { displayName: name });
  await g.sendEmailVerification(user).catch(() => {}); // Google emails a link to confirm the address
  return person(user);
}

export async function logInWithEmail(email, password) {
  const g = await load();
  const { user } = await g.signInWithEmailAndPassword(g.auth, email, password);
  return person(user);
}

export async function sendPasswordReset(email) {
  const g = await load();
  await g.sendPasswordResetEmail(g.auth, email);
}

export async function resendVerification() {
  const g = await load();
  if (g.auth.currentUser) await g.sendEmailVerification(g.auth.currentUser);
}

// After someone clicks the link in the verification email, this picks that up.
export async function refreshAccount() {
  const g = await load();
  if (!g.auth.currentUser) return null;
  await g.auth.currentUser.reload();
  await g.auth.currentUser.getIdToken(true);
  return person(g.auth.currentUser);
}

