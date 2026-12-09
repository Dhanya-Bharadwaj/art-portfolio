import { useEffect, useState } from "react";
import { sendMessage } from "../api";
import { artist } from "../config";
import { currentToken, googleSignInReady, preloadGoogleSignIn, signInWithGoogle, signOutGoogle } from "../google";
import Reveal from "./Reveal";
import SectionTitle from "./SectionTitle";

// What to say when Google's sign-in window doesn't finish
const SIGN_IN_PROBLEMS = {
  "auth/popup-closed-by-user": "The Google window was closed before signing in. Please try again.",
  "auth/cancelled-popup-request": "The Google window was closed before signing in. Please try again.",
  "auth/popup-blocked": "Your browser blocked the Google window. Allow pop-ups for this site and press Send again.",
  "auth/unauthorized-domain": "This website isn't allowed to use Google sign-in yet. Please email me instead.",
};

export default function Contact() {
  const [form, setForm] = useState({ name: "", email: "", message: "" });
  const [who, setWho] = useState(null); // { name, email } once someone has signed in with Google
  const [status, setStatus] = useState("idle"); // idle | signing | sending | sent | error
  const [problem, setProblem] = useState("");
  const update = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  // "Enquire" buttons on the cards pre-fill the message
  useEffect(() => {
    const onEnquire = (e) =>
      setForm((f) => ({ ...f, message: `Hi! I'm interested in "${e.detail.title}". Could you share the price and availability?` }));
    window.addEventListener("enquire", onEnquire);
    return () => window.removeEventListener("enquire", onEnquire);
  }, []);

  const fail = (text) => {
    setProblem(text);
    setStatus("error");
  };

  const submit = async () => {
    setProblem("");
    if (!form.name.trim() || !form.message.trim()) return fail("Please add your name and a message.");
    if (!googleSignInReady && !/^\S+@\S+\.\S+$/.test(form.email)) return fail("Please add an email address so I can reply.");

    let token = null;
    if (googleSignInReady) {
      try {
        token = who ? await currentToken() : null;
        if (!token) {
          setStatus("signing");
          setWho(await signInWithGoogle());
          token = await currentToken();
        }
      } catch (e) {
        return fail(SIGN_IN_PROBLEMS[e?.code] || "Couldn't sign in with Google. Please try again, or email me directly.");
      }
    }

    setStatus("sending");
    try {
      await sendMessage(googleSignInReady ? { name: form.name, message: form.message, id_token: token } : form);
      setForm({ name: "", email: "", message: "" });
      setStatus("sent");
    } catch {
      fail("Couldn't send. Check your connection and try again.");
    }
  };

  const changeAccount = async () => {
    await signOutGoogle().catch(() => {});
    setWho(null);
  };

  const busy = status === "signing" || status === "sending";
  const label = status === "signing" ? "Opening Google…" : status === "sending" ? "Sending…" : googleSignInReady && !who ? "Continue with Google & send" : "Send message";

  return (
    <section className="section contact" id="contact">
      <div className="contact-grid">
        <Reveal dir="left" className="contact-intro">
          <SectionTitle>Say hello</SectionTitle>
          <p>Questions about a piece, a custom request, or just a kind word. Write here or email <a href={`mailto:${artist.email}`}>{artist.email}</a>.</p>
          <a className="btn ghost" href={artist.instagram} target="_blank" rel="noreferrer">Follow {artist.handle}</a>
        </Reveal>
        <Reveal dir="right" className="form-card">
          <div className="form" onFocus={preloadGoogleSignIn}>
            <label>Name<input value={form.name} onChange={update("name")} maxLength={80} autoComplete="name" /></label>
            {!googleSignInReady && (
              <label>Email<input type="email" value={form.email} onChange={update("email")} maxLength={120} autoComplete="email" /></label>
            )}
            <label>Message<textarea rows={5} value={form.message} onChange={update("message")} maxLength={2000} /></label>
            {googleSignInReady && (
              <p className="sending-as">
                {who ? (
                  <>Sending as <strong>{who.name || who.email}</strong> ({who.email}). <button type="button" className="link-btn" onClick={changeAccount}>Not you?</button></>
                ) : (
                  "You'll sign in with Google when you press send, so I know where to reply."
                )}
              </p>
            )}
            <button className="btn" onClick={submit} disabled={busy}>{label}</button>
            <p className={status === "error" ? "status bad" : "status"} role="status">
              {status === "sent" && "Sent. I'll reply soon."}
              {status === "error" && problem}
            </p>
          </div>
        </Reveal>
      </div>
    </section>
  );
}
