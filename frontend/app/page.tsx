"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { API, api } from "./lib/api";

type User = { id: string; name: string; email: string };
type Party = { id: string; name: string; event_date: string; currency: string; suggested_budget: number; member_count: number; status: string };

export default function Home() {
  const [user, setUser] = useState<User | null>(null);
  const [parties, setParties] = useState<Party[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api<User>("/auth/me")
      .then(async (current) => { setUser(current); setParties(await api<Party[]>("/parties")); })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  async function logout() {
    try { await api("/auth/logout", { method: "POST" }); setUser(null); setParties([]); }
    catch (e) { setError(e instanceof Error ? e.message : "Sign out failed"); }
  }

  return <main className="container">
    <header className="nav">
      <Link className="brand" href="/">Merry<span>Match</span> 🎁</Link>
      {user ? <div className="row"><span className="muted">{user.name}</span><button className="button secondary" onClick={logout}>Sign out</button></div>
        : <a className="button" href={`${API}/auth/google`}>Continue with Google</a>}
    </header>
    {!user ? <section className="hero">
      <div><div className="eyebrow">A little mystery. A lot of joy.</div><h1>Make gifting<br/><span style={{color:"#b33b35"}}>magical.</span></h1>
        <p className="muted" style={{fontSize:18,maxWidth:520}}>Create a Secret Santa party, invite your favourite people, share wishlists privately and let the surprise begin.</p>
        <a className="button" href={`${API}/auth/google`}>🎄 Sign in with Google</a><p className="muted">We never see or store your Google password.</p>
      </div>
      <div className="panel" style={{background:"#f0f3eb",textAlign:"center"}}><div style={{fontSize:76}}>🎁</div><h2>The best gifts come with a little mystery.</h2><p className="muted">One party. One secret match. A wishlist only your Secret Santa can see.</p></div>
    </section> : <section style={{padding:"42px 0"}}>
      <div className="row" style={{justifyContent:"space-between"}}><div><div className="eyebrow">Your festive corner</div><h1 style={{fontSize:42}}>Hello, {user.name.split(" ")[0]}!</h1><p className="muted">Your parties and gift plans live here.</p></div><Link className="button" href="/party/new">＋ Create a party</Link></div>
      <h2>Your parties</h2>{error&&<p className="error">{error}</p>}
      {loading ? "Loading…" : parties.length === 0 ? <div className="panel"><h3>No parties yet ✨</h3><p className="muted">Create your first party or open an invitation from a friend.</p><Link className="button" href="/party/new">Create your first party</Link></div>
        : <div className="grid">{parties.map(p => <Link className="party-card" href={`/party/${p.id}`} key={p.id}><span className="pill">{p.status}</span><h3>{p.name}</h3><p className="muted">📅 {p.event_date}</p><p className="muted">🎁 Suggested: {p.currency} {p.suggested_budget}</p><p className="muted">👥 {p.member_count} participants</p></Link>)}</div>}
    </section>}
    <footer className="muted" style={{borderTop:"1px solid #e7e4dc",padding:"24px 0"}}>MerryMatch · Keep the surprise. Share the joy.</footer>
  </main>;
}
