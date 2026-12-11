"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api } from "../lib/api";
import UserMenu, { Avatar, type Me } from "../components/UserMenu";

type Party = { id: string; name: string; status: string; my_role: string };

export default function ProfilePage() {
  const router = useRouter();
  function goBack() {
    // The avatar menu links here as /profile?from=<page>; return there, or to the dashboard.
    const from = new URLSearchParams(window.location.search).get("from") || "/";
    router.push(from.startsWith("/") && !from.startsWith("//") && !from.startsWith("/profile") ? from : "/");
  }
  const [user, setUser] = useState<Me | null>(null);
  const [parties, setParties] = useState<Party[]>([]);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    api<Me>("/auth/me")
      .then(async current => { setUser(current); setName(current.name); setParties(await api<Party[]>("/parties")); })
      .catch(() => setUser(null))
      .finally(() => setLoading(false));
  }, []);

  async function save(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true); setError(""); setMessage("");
    try {
      const updated = await api<Me>("/auth/me", { method: "PATCH", body: JSON.stringify({ name }) });
      setUser(updated); setName(updated.name); setEditing(false); setMessage("Profile updated.");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not save profile"); }
    finally { setBusy(false); }
  }

  const header = <header className="nav"><Link className="brand" href="/">Merry<span>Match</span> 🎁</Link>{user && <UserMenu user={user} />}</header>;

  if (loading) return <main className="container">{header}<p className="muted">Loading…</p></main>;
  if (!user) return <main className="container">{header}
    <section className="panel" style={{ maxWidth: 520, margin: "60px auto" }}><h2>Sign in to see your profile</h2>
      <Link className="button" href={`/login?next=${encodeURIComponent("/profile")}`}>Sign in</Link></section>
  </main>;

  const adminCount = parties.filter(p => p.my_role === "ADMIN").length;
  const memberSince = new Date(user.created_at).toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" });

  return <main className="container">{header}
    <section style={{ maxWidth: 720, margin: "28px auto 42px" }}>
      <button className="back-link" onClick={goBack}>← Back</button>
      <div className="eyebrow" style={{ marginTop: 18 }}>Your account</div><h1 style={{ fontSize: 44 }}>Profile</h1>

      <div className="panel">
        <div className="row" style={{ gap: 20 }}>
          <Avatar user={user} size={88} />
          <div style={{ minWidth: 0 }}>
            <h2 style={{ margin: "0 0 4px" }}>{user.name}</h2>
            <div className="muted">{user.email}</div>
            <div className="muted" style={{ fontSize: 13 }}>Member since {memberSince}</div>
          </div>
        </div>

        {editing ? <form onSubmit={save} style={{ marginTop: 18 }}>
          <div className="field"><label htmlFor="name">Display name</label>
            <input id="name" required maxLength={160} value={name} onChange={e => setName(e.target.value)} autoFocus />
            <span className="muted" style={{ fontSize: 13 }}>This is the name other party members and your Secret Santa will see.</span></div>
          <div className="row">
            <button className="button" disabled={busy || !name.trim()}>{busy ? "Saving…" : "Save changes"}</button>
            <button type="button" className="button secondary" onClick={() => { setEditing(false); setName(user.name); setError(""); }}>Cancel</button>
          </div>
        </form> : <div style={{ marginTop: 18 }}>
          <dl className="details">
            <dt>Display name</dt><dd>{user.name}</dd>
            <dt>Email</dt><dd>{user.email}</dd>
            <dt>Signed in with</dt><dd>{user.sign_in === "google" ? <span className="pill">Google</span> : <span className="pill">Email code</span>}</dd>
            <dt>Profile photo</dt><dd>{user.sign_in === "google" ? "Synced from your Google account" : "Your initials (sign in with Google once to use your Google photo)"}</dd>
          </dl>
          <button className="button" onClick={() => { setEditing(true); setMessage(""); }}>✏️ Edit profile</button>
        </div>}
        {message && <p className="success">{message}</p>}
        {error && <p className="error">{error}</p>}
      </div>

      <div className="grid" style={{ marginTop: 16 }}>
        <div className="panel"><div className="muted">Parties joined</div><div className="stat">{parties.length}</div></div>
        <div className="panel"><div className="muted">Parties you host</div><div className="stat">{adminCount}</div></div>
      </div>

      {parties.length > 0 && <div className="panel" style={{ marginTop: 16 }}>
        <h3 style={{ marginTop: 0 }}>Your parties</h3>
        {parties.map(p => <Link key={p.id} href={`/party/${p.id}`} className="row" style={{ justifyContent: "space-between", padding: "10px 0", borderTop: "1px solid #eeeae1" }}>
          <span>{p.name}</span><span className="row" style={{ gap: 6 }}>{p.my_role === "ADMIN" && <span className="pill">Host</span>}<span className="pill">{p.status}</span></span>
        </Link>)}
      </div>}
    </section>
  </main>;
}
