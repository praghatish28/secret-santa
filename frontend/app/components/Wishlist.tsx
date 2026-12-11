"use client";
import { useEffect, useRef, useState } from "react";

export type Wish = { id: string; title: string; description?: string | null; estimated_price?: number | null; product_url?: string | null; priority: number };

const PRIORITY: Record<number, { label: string; className: string }> = {
  1: { label: "Low", className: "prio-low" }, 2: { label: "Low", className: "prio-low" },
  3: { label: "Medium", className: "prio-mid" },
  4: { label: "High", className: "prio-high" }, 5: { label: "High", className: "prio-high" },
};

function hostOf(url: string) {
  try { return new URL(url).hostname.replace(/^www\./, ""); } catch { return "link"; }
}

/** One wishlist row: title + price at a glance, "View details" expands the rest. */
export function WishCard({ wish, currency, onRemove }: { wish: Wish; currency: string; onRemove?: () => void }) {
  const [open, setOpen] = useState(false);
  const prio = PRIORITY[wish.priority] ?? PRIORITY[3];
  return <div className={`wish-card${open ? " open" : ""}`}>
    <div className="wish-head">
      <strong className="wish-title">{wish.title}</strong>
      <div className="wish-meta">
        <span className="row" style={{ gap: 6, flexWrap: "nowrap" }}>
          <span className={`pill ${prio.className}`}>{prio.label}</span>
          {wish.estimated_price != null && <span className="muted" style={{ fontSize: 13, whiteSpace: "nowrap" }}>{currency} {wish.estimated_price}</span>}
        </span>
        <button className="link-button" aria-expanded={open} onClick={() => setOpen(v => !v)}>{open ? "Hide details ▴" : "View details ▾"}</button>
      </div>
    </div>
    {open && <div className="wish-body">
      <dl className="details" style={{ margin: 0 }}>
        <dt>Description</dt><dd>{wish.description || <span className="muted">—</span>}</dd>
        <dt>Estimated price</dt><dd>{wish.estimated_price != null ? `${currency} ${wish.estimated_price}` : <span className="muted">—</span>}</dd>
        <dt>Priority</dt><dd>{prio.label}</dd>
        <dt>Product link</dt><dd>{wish.product_url
          ? <a href={wish.product_url} target="_blank" rel="noopener noreferrer" className="wish-link">{hostOf(wish.product_url)} ↗</a>
          : <span className="muted">—</span>}</dd>
      </dl>
      {onRemove && <button className="button secondary danger-text" style={{ marginTop: 12 }} onClick={onRemove}>Remove</button>}
    </div>}
  </div>;
}

/** Small centred popup over the page. Closes on Esc, the ✕ button, or a click on the backdrop. */
export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: React.ReactNode }) {
  const dialog = useRef<HTMLDivElement>(null);
  const closeRef = useRef(onClose);
  closeRef.current = onClose;
  // Runs once when the popup opens: focus the first field, lock page scroll, listen for Esc.
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => { if (event.key === "Escape") closeRef.current(); };
    document.addEventListener("keydown", onKey);
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    dialog.current?.querySelector<HTMLElement>("input,textarea,select")?.focus();
    return () => { document.removeEventListener("keydown", onKey); document.body.style.overflow = previousOverflow; };
  }, []);
  return <div className="modal-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
    <div className="modal" role="dialog" aria-modal="true" aria-label={title} ref={dialog}>
      <div className="modal-head"><h3 style={{ margin: 0 }}>{title}</h3><button className="icon-button" aria-label="Close" onClick={onClose}>✕</button></div>
      {children}
    </div>
  </div>;
}
