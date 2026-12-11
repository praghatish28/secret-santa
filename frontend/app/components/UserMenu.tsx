"use client";
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { api } from "../lib/api";

export type Me = { id: string; name: string; email: string; avatar_url: string | null; created_at: string; sign_in: "google" | "email" };

export function Avatar({ user, size = 40 }: { user: Pick<Me, "name" | "avatar_url">; size?: number }) {
  const [broken, setBroken] = useState(false);
  const initials = user.name.split(/\s+/).filter(Boolean).slice(0, 2).map(part => part[0]?.toUpperCase()).join("") || "?";
  if (user.avatar_url && !broken) {
    return <img className="avatar" src={user.avatar_url} alt="" width={size} height={size}
      referrerPolicy="no-referrer" onError={() => setBroken(true)} style={{ width: size, height: size }} />;
  }
  return <span className="avatar avatar-fallback" aria-hidden="true"
    style={{ width: size, height: size, fontSize: size * 0.4 }}>{initials}</span>;
}

/** Header avatar with dropdown. Pass `user` if the page already loaded it, otherwise it fetches /auth/me. */
export default function UserMenu({ user: given }: { user?: Me | null }) {
  const [user, setUser] = useState<Me | null>(given ?? null);
  const [checked, setChecked] = useState(given !== undefined);
  const [open, setOpen] = useState(false);
  const wrapper = useRef<HTMLDivElement>(null);
  const pathname = usePathname();

  useEffect(() => {
    if (given !== undefined) { setUser(given); setChecked(true); return; }
    api<Me>("/auth/me").then(setUser).catch(() => setUser(null)).finally(() => setChecked(true));
  }, [given]);

  useEffect(() => {
    if (!open) return;
    const onClick = (event: MouseEvent) => { if (!wrapper.current?.contains(event.target as Node)) setOpen(false); };
    const onKey = (event: KeyboardEvent) => { if (event.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", onClick);
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("mousedown", onClick); document.removeEventListener("keydown", onKey); };
  }, [open]);

  async function logout() {
    try { await api("/auth/logout", { method: "POST" }); } catch { /* session may already be gone */ }
    window.location.href = "/";
  }

  if (!checked) return <span className="avatar avatar-fallback" style={{ width: 40, height: 40 }} />;
  if (!user) return <Link className="button" href={`/login?next=${encodeURIComponent(pathname)}`}>Sign in</Link>;

  return <div className="user-menu" ref={wrapper}>
    <button className="avatar-button" aria-haspopup="menu" aria-expanded={open} aria-label="Account menu"
      onClick={() => setOpen(current => !current)}>
      <Avatar user={user} />
    </button>
    {open && <div className="menu" role="menu">
      <div className="menu-head">
        <Avatar user={user} size={48} />
        <div style={{ minWidth: 0 }}><strong className="truncate">{user.name}</strong><div className="muted truncate" style={{ fontSize: 13 }}>{user.email}</div></div>
      </div>
      <Link role="menuitem" className="menu-item" href={pathname.startsWith("/profile") ? pathname : `/profile?from=${encodeURIComponent(pathname)}`} onClick={() => setOpen(false)}>👤 View profile</Link>
      <Link role="menuitem" className="menu-item" href="/" onClick={() => setOpen(false)}>🎄 My parties</Link>
      <Link role="menuitem" className="menu-item" href="/party/new" onClick={() => setOpen(false)}>＋ Create a party</Link>
      <button role="menuitem" className="menu-item danger" onClick={logout}>↩ Sign out</button>
    </div>}
  </div>;
}
