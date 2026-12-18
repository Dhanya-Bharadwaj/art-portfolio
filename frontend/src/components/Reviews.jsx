import { useEffect, useMemo, useState } from "react";
import { motion } from "framer-motion";
import { getReviews, sendReview } from "../api";
import Reveal from "./Reveal";
import SectionTitle from "./SectionTitle";
import Select from "./Select";

const MAX = 800;
const FIRST = 6;

function Star({ filled, size = 18 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true" className={filled ? "star on" : "star"}>
      <path d="M12 2.6l2.9 5.9 6.5.9-4.7 4.6 1.1 6.5L12 17.4l-5.8 3.1 1.1-6.5L2.6 9.4l6.5-.9L12 2.6z" />
    </svg>
  );
}

export const Stars = ({ value, size }) => (
  <span className="stars" role="img" aria-label={`${value} out of 5 stars`}>
    {[1, 2, 3, 4, 5].map((n) => <Star key={n} filled={n <= Math.round(value)} size={size} />)}
  </span>
);

const when = (iso) => {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "" : d.toLocaleDateString("en-IN", { month: "short", year: "numeric" });
};

function StarPicker({ value, onChange }) {
  const [hover, setHover] = useState(0);
  const shown = hover || value;
  const words = ["", "Not for me", "It was okay", "Good", "Really good", "Loved it"];
  return (
    <div>
      <div className="star-pick" role="radiogroup" aria-label="Your rating" onPointerLeave={() => setHover(0)}>
        {[1, 2, 3, 4, 5].map((n) => (
          <button
            key={n} type="button" role="radio" aria-checked={value === n} aria-label={`${n} star${n > 1 ? "s" : ""}`}
            className={n <= shown ? "pick on" : "pick"} onPointerEnter={() => setHover(n)} onClick={() => onChange(n)}
          >
            <Star filled={n <= shown} size={34} />
          </button>
        ))}
      </div>
      <p className="star-word" aria-live="polite">{words[shown] || "Tap a star"}</p>
    </div>
  );
}

function ReviewForm({ artworks, onClose }) {
  const [form, setForm] = useState({ name: "", rating: 0, text: "", art_id: "", website: "" });
  const [status, setStatus] = useState("idle"); // idle | sending | done | error
  const [problem, setProblem] = useState("");
  const [pending, setPending] = useState(true);
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const options = useMemo(
    () => [{ value: "", label: "The shop in general" }, ...artworks.map((a) => ({ value: a.id, label: a.title }))],
    [artworks]
  );

  const submit = async (e) => {
    e.preventDefault();
    setProblem("");
    if (!form.rating) return setProblem("Please tap a star to rate.");
    if (form.name.trim().length < 2) return setProblem("Please add your name.");
    if (form.text.trim().length < 10) return setProblem("Please write a few words about your experience.");
    setStatus("sending");
    try {
      const res = await sendReview({ name: form.name.trim(), rating: form.rating, text: form.text.trim(), art_id: form.art_id || null, website: form.website });
      setPending(res.pending !== false);
      setStatus("done");
    } catch (err) {
      setProblem(err.message || "Couldn't send your review. Please try again.");
      setStatus("error");
    }
  };

  if (status === "done") {
    return (
      <motion.div className="review-thanks" initial={{ opacity: 0, scale: 0.96 }} animate={{ opacity: 1, scale: 1 }}>
        <div className="thanks-ic" aria-hidden="true">♥</div>
        <h3>Thank you!</h3>
        <p>{pending ? "Your review is saved. It will appear here once I've had a quick look." : "Your review is now live. It means a lot."}</p>
        <button className="btn ghost" onClick={onClose}>Close</button>
      </motion.div>
    );
  }

  return (
    <motion.form className="review-form" onSubmit={submit} noValidate initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }}>
      <h3>Share your experience</h3>
      <StarPicker value={form.rating} onChange={(rating) => setForm((f) => ({ ...f, rating }))} />
      <div className="review-grid">
        <label>
          Your name
          <input value={form.name} onChange={set("name")} maxLength={60} autoComplete="given-name" placeholder="e.g. Ananya" />
        </label>
        <div className="field-select">
          <Select label="What is it about?" value={form.art_id} onChange={(art_id) => setForm((f) => ({ ...f, art_id }))} options={options} />
        </div>
      </div>
      <label>
        Your review
        <textarea value={form.text} onChange={set("text")} maxLength={MAX} rows={4} placeholder="How did the piece look when it arrived? Would you recommend it?" />
        <span className="count">{form.text.length} / {MAX}</span>
      </label>
      {/* hidden box for spam bots: real people never see or fill it */}
      <input className="hp" tabIndex={-1} autoComplete="off" aria-hidden="true" value={form.website} onChange={set("website")} name="website" />
      <p className="status err" role="alert">{problem}</p>
      <div className="btn-row">
        <button className="btn" disabled={status === "sending"}>{status === "sending" ? "Sending…" : "Post my review"}</button>
        <button type="button" className="btn ghost" onClick={onClose}>Cancel</button>
      </div>
    </motion.form>
  );
}

export default function Reviews({ artworks }) {
  const [data, setData] = useState({ reviews: [], count: 0, average: 0 });
  const [loaded, setLoaded] = useState(false);
  const [writing, setWriting] = useState(false);
  const [all, setAll] = useState(false);

  useEffect(() => {
    getReviews().then(setData).catch(() => {}).finally(() => setLoaded(true));
  }, []);

  const list = all ? data.reviews : data.reviews.slice(0, FIRST);

  return (
    <section className="section" id="reviews">
      <SectionTitle sub="Words from people who brought a piece home.">Kind words</SectionTitle>

      <Reveal className="review-top">
        {data.count > 0 ? (
          <div className="review-score">
            <strong>{data.average.toFixed(1)}</strong>
            <div>
              <Stars value={data.average} size={22} />
              <span>{data.count} {data.count === 1 ? "review" : "reviews"}</span>
            </div>
          </div>
        ) : (
          <p className="review-empty">{loaded ? "No reviews yet. Bought something? I'd love to hear about it." : ""}</p>
        )}
        {!writing && <button className="btn" onClick={() => setWriting(true)}>Write a review</button>}
      </Reveal>

      {writing && <div className="review-panel"><ReviewForm artworks={artworks} onClose={() => setWriting(false)} /></div>}

      {list.length > 0 && (
        <div className="review-grid-list">
          {list.map((r, i) => (
            <Reveal key={r.id} delay={(i % 3) * 0.08} className="review-card">
              <Stars value={r.rating} />
              <p className="review-text">{r.text}</p>
              <div className="review-by">
                <span className="avatar" aria-hidden="true">{r.name.trim().charAt(0).toUpperCase()}</span>
                <div>
                  <strong>{r.name}</strong>
                  <span>{[r.art_title && `About ${r.art_title}`, when(r.created_at)].filter(Boolean).join(" · ")}</span>
                </div>
              </div>
            </Reveal>
          ))}
        </div>
      )}
      {data.reviews.length > FIRST && (
        <button className="btn ghost review-more" onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${data.reviews.length} reviews`}</button>
      )}
    </section>
  );
}
