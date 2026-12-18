import { useEffect, useId, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";

// A dropdown that matches the shop's look (the browser's own list can't be styled).
// options = [{ value, label }]   Works with mouse, touch and keyboard (arrows, Enter, Esc, Home, End).
export default function Select({ label, value, onChange, options, className = "" }) {
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const root = useRef(null);
  const id = useId();
  const current = options.find((o) => o.value === value) || options[0];

  useEffect(() => {
    if (!open) return;
    const away = (e) => { if (!root.current?.contains(e.target)) setOpen(false); };
    document.addEventListener("pointerdown", away);
    return () => document.removeEventListener("pointerdown", away);
  }, [open]);

  const show = () => {
    setActive(Math.max(0, options.findIndex((o) => o.value === value)));
    setOpen(true);
  };
  const pick = (o) => {
    onChange(o.value);
    setOpen(false);
    root.current?.querySelector("button.sel-btn")?.focus();
  };

  const onKey = (e) => {
    if (!open) {
      if (["ArrowDown", "ArrowUp", "Enter", " "].includes(e.key)) { e.preventDefault(); show(); }
      return;
    }
    if (e.key === "Escape") { e.preventDefault(); setOpen(false); }
    else if (e.key === "ArrowDown") { e.preventDefault(); setActive((i) => (i + 1) % options.length); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setActive((i) => (i - 1 + options.length) % options.length); }
    else if (e.key === "Home") { e.preventDefault(); setActive(0); }
    else if (e.key === "End") { e.preventDefault(); setActive(options.length - 1); }
    else if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(options[active]); }
    else if (e.key === "Tab") setOpen(false);
  };

  return (
    <div className={`sel ${className}`} ref={root} onKeyDown={onKey}>
      {label && <span className="sel-label" id={`${id}-l`}>{label}</span>}
      <div className="sel-wrap">
        <button
          type="button" className={open ? "sel-btn open" : "sel-btn"} onClick={() => (open ? setOpen(false) : show())}
          aria-haspopup="listbox" aria-expanded={open} aria-labelledby={label ? `${id}-l` : undefined} aria-controls={`${id}-list`}
        >
          <span>{current.label}</span>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M6 9l6 6 6-6" /></svg>
        </button>
        <AnimatePresence>
          {open && (
            <motion.ul
              id={`${id}-list`} className="sel-list" role="listbox" aria-labelledby={label ? `${id}-l` : undefined}
              initial={{ opacity: 0, y: -8, scale: 0.97 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: -6, scale: 0.98 }} transition={{ duration: 0.16 }}
            >
              {options.map((o, i) => (
                <li
                  key={o.value} role="option" aria-selected={o.value === value}
                  className={`${i === active ? "act" : ""} ${o.value === value ? "sel-on" : ""}`}
                  onPointerEnter={() => setActive(i)} onClick={() => pick(o)}
                >
                  <span>{o.label}</span>
                  {o.value === value && (
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>
                  )}
                </li>
              ))}
            </motion.ul>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}
