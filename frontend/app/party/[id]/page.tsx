"use client";
import { use, useEffect, useState } from "react";
import Link from "next/link";
import { api } from "../../lib/api";

type Party = { id:string; name:string; event_date:string; suggested_budget:number; currency:string; status:string; member_count:number; max_wishes:number; my_role:string };
type Member = { member_id:string; name:string; role:string };
type Wish = { id:string; title:string; description?:string; estimated_price?:number; product_url?:string; priority:number };

export default function PartyPage({ params }: { params: Promise<{id:string}> }) {
  const { id } = use(params);
  const [party,setParty] = useState<Party|null>(null);
  const [members,setMembers] = useState<Member[]>([]);
  const [invite,setInvite] = useState("");
  const [message,setMessage] = useState("");
  const [match,setMatch] = useState("");
  const [wishes,setWishes] = useState<Wish[]>([]);
  const [recipientWishes,setRecipientWishes] = useState<Wish[]>([]);
  const [title,setTitle] = useState("");
  const [description,setDescription] = useState("");
  const [price,setPrice] = useState("");
  const [url,setUrl] = useState("");
  const [priority,setPriority] = useState("3");

  async function load() {
    try {
      const p = await api<Party>(`/parties/${id}`);
      setParty(p);
      setMembers(await api<Member[]>(`/parties/${id}/members`));
      setWishes(await api<Wish[]>(`/parties/${id}/wishlist/me`));
    } catch (e) { setMessage(e instanceof Error ? e.message : "Unable to load party"); }
  }
  useEffect(() => { load(); }, [id]);

  async function makeInvite() {
    try {
      const result = await api<{invite_url:string}>(`/parties/${id}/invitations`,{method:"POST"});
      setInvite(result.invite_url);
    } catch (e) { setMessage(e instanceof Error ? e.message : "Invite failed"); }
  }
  async function draw() {
    if (!window.confirm("Draw now? This cannot be undone.")) return;
    try { await api(`/parties/${id}/draw`,{method:"POST"}); setMessage("The draw is complete!"); await load(); }
    catch (e) { setMessage(e instanceof Error ? e.message : "Draw failed"); }
  }
  async function reveal() {
    try {
      const result = await api<{recipient:{name:string}}>(`/parties/${id}/assignments/me`);
      setMatch(result.recipient.name);
      setRecipientWishes(await api<Wish[]>(`/parties/${id}/assignments/me/wishlist`));
    } catch (e) { setMessage(e instanceof Error ? e.message : "Your assignment is not available yet"); }
  }
  async function addWish(event:React.FormEvent) {
    event.preventDefault();
    try {
      await api(`/parties/${id}/wishlist`,{method:"POST",body:JSON.stringify({
        title,description:description||null,estimated_price:price?Number(price):null,
        product_url:url||null,priority:Number(priority)
      })});
      setTitle(""); setDescription(""); setPrice(""); setUrl(""); setPriority("3");
      setWishes(await api<Wish[]>(`/parties/${id}/wishlist/me`));
      setMessage("Wish added!");
    } catch (e) { setMessage(e instanceof Error ? e.message : "Could not add wish"); }
  }
  async function removeWish(wishId:string) {
    try {
      await api(`/wishlist/${wishId}`,{method:"DELETE"});
      setWishes(current => current.filter(w => w.id !== wishId));
    } catch (e) { setMessage(e instanceof Error ? e.message : "Could not remove wish"); }
  }
  async function copyInvite() {
    try { await navigator.clipboard.writeText(invite); setMessage("Invite link copied."); }
    catch { setMessage("Copy failed. Select and copy the invitation link."); }
  }

  if (!party) return <main className="container"><Link href="/">← Dashboard</Link><p>{message || "Loading…"}</p></main>;
  return <main className="container">
    <header className="nav"><Link className="brand" href="/">Merry<span>Match</span> 🎁</Link><Link href="/">Dashboard</Link></header>
    <section style={{padding:"38px 0"}}>
      <div className="eyebrow">Your Secret Santa party</div><h1 style={{fontSize:46}}>{party.name}</h1>
      <p className="muted">📅 {party.event_date} · 🎁 Suggested budget {party.currency} {party.suggested_budget} · {party.member_count} participants</p>
      <div className="grid" style={{marginTop:24}}>
        {party.my_role === "ADMIN" && <div className="panel">
          <h3>Invite your friends</h3><p className="muted">Create a private link to share.</p>
          <button className="button" onClick={makeInvite}>Generate invite link</button>
          {invite && <div className="field"><input readOnly value={invite}/><button className="button secondary" onClick={copyInvite}>Copy link</button></div>}
        </div>}
        <div className="panel">
          <h3>Secret Santa draw</h3><p className="muted">Only the party admin can start the draw. Each person sees only their own match.</p>
          {party.status === "DRAWN" ? <button className="button" onClick={reveal}>Reveal my person</button>
            : party.my_role === "ADMIN" ? <button className="button" onClick={draw}>Draw Secret Santa</button>
            : <span className="pill">Waiting for admin to draw</span>}
          {match && <div className="success" style={{marginTop:14}}>🎁 You're gifting: <strong>{match}</strong>
            <h4>Their wishlist</h4>
            {recipientWishes.length ? recipientWishes.map(w => <div key={w.id} style={{padding:"9px 0",borderTop:"1px solid #e8e5dc"}}>
              <strong>{w.title}</strong>{w.estimated_price && <span className="muted"> · {party.currency} {w.estimated_price}</span>}
              {w.description && <p className="muted">{w.description}</p>}
              {w.product_url && <a href={w.product_url} target="_blank" rel="noreferrer" className="muted">View gift idea ↗</a>}
            </div>) : <p className="muted">No wishlist items yet.</p>}
          </div>}
        </div>
      </div>
      <div className="grid" style={{marginTop:18}}>
        <div className="panel">
          <h2>My wishlist</h2><p className="muted">Only your assigned Secret Santa can see these wishes after the draw. {wishes.length}/{party.max_wishes} added.</p>
          {wishes.map(w => <div key={w.id} className="row" style={{justifyContent:"space-between",padding:"9px 0",borderBottom:"1px solid #eee"}}>
            <div><strong>{w.title}</strong>{w.estimated_price && <div className="muted">{party.currency} {w.estimated_price}</div>}</div>
            {party.status !== "DRAWN" && <button className="button secondary" onClick={() => removeWish(w.id)}>Remove</button>}
          </div>)}
          {party.status !== "DRAWN" && wishes.length < party.max_wishes && <form onSubmit={addWish}>
            <div className="field"><label>Gift idea</label><input required value={title} onChange={e=>setTitle(e.target.value)} placeholder="What would you love?"/></div>
            <div className="field"><label>Description (optional)</label><textarea value={description} onChange={e=>setDescription(e.target.value)} rows={2}/></div>
            <div className="grid"><div className="field"><label>Estimated price (optional)</label><input type="number" min="1" value={price} onChange={e=>setPrice(e.target.value)}/></div>
              <div className="field"><label>Priority</label><select value={priority} onChange={e=>setPriority(e.target.value)}><option value="1">Low</option><option value="3">Medium</option><option value="5">High</option></select></div></div>
            <div className="field"><label>Product link (optional)</label><input type="url" value={url} onChange={e=>setUrl(e.target.value)} placeholder="https://…"/></div>
            <button className="button">Add to wishlist</button>
          </form>}
          {party.status === "DRAWN" && <p className="muted">Your wishlist is locked after the draw.</p>}
        </div>
        <div className="panel"><h2>Participants</h2>
          {members.map(m => <div className="row" key={m.member_id} style={{padding:"10px 0",borderBottom:"1px solid #eee"}}>👤 <strong>{m.name}</strong>{m.role==="ADMIN"&&<span className="pill">Admin</span>}</div>)}
        </div>
      </div>
      {message && <p className="success">{message}</p>}
    </section>
  </main>;
}
