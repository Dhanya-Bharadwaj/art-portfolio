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
