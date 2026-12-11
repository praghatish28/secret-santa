"use client";
import { use, useEffect, useState } from "react";
import Link from "next/link";
import { api } from "../../lib/api";
import UserMenu, { Avatar } from "../../components/UserMenu";
import { Modal, WishCard, type Wish } from "../../components/Wishlist";

type Party = { id:string; name:string; event_date:string; suggested_budget:number; currency:string; status:string; member_count:number; max_wishes:number; my_role:string; reshuffle_count:number; revealed_count?:number };
type Member = { member_id:string; name:string; avatar_url:string|null; role:string };

export default function PartyPage({ params }: { params: Promise<{id:string}> }) {
  const { id } = use(params);
  const [party,setParty] = useState<Party|null>(null);
  const [members,setMembers] = useState<Member[]>([]);
  const [invite,setInvite] = useState("");
  const [showShareOptions,setShowShareOptions] = useState(false);
  const [message,setMessage] = useState("");
  const [match,setMatch] = useState<{name:string; avatar_url:string|null}|null>(null);
  const [wishes,setWishes] = useState<Wish[]>([]);
  const [recipientWishes,setRecipientWishes] = useState<Wish[]>([]);
  const [title,setTitle] = useState("");
  const [description,setDescription] = useState("");
  const [price,setPrice] = useState("");
  const [url,setUrl] = useState("");
  const [priority,setPriority] = useState("3");
  const [adding,setAdding] = useState(false);
  const [wishError,setWishError] = useState("");
  const [savingWish,setSavingWish] = useState(false);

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
    if (!window.confirm("Draw now? Everyone will get an email to reveal their person.")) return;
    try { await api(`/parties/${id}/draw`,{method:"POST"}); setMessage("The draw is complete! Everyone has been emailed."); await load(); }
    catch (e) { setMessage(e instanceof Error ? e.message : "Draw failed"); }
  }
  function revealedWarning() {
    const seen = party?.revealed_count ?? 0;
    return seen > 0 ? `\n\n⚠️ ${seen} of ${party?.member_count} people have already seen their match.` : "";
  }
  async function reshuffle() {
    if (!window.confirm(`Reshuffle the draw? Everyone gets a new person (nobody keeps their current one) and is emailed.${revealedWarning()}\n\nAll members will see that the draw was reshuffled.`)) return;
    try {
      await api(`/parties/${id}/reshuffle`,{method:"POST"});
      setMatch(null); setRecipientWishes([]);
      setMessage("The draw was reshuffled. Everyone has been emailed."); await load();
    } catch (e) { setMessage(e instanceof Error ? e.message : "Reshuffle failed"); }
  }
  async function reopen() {
    if (!window.confirm(`Cancel the draw and reopen the party? Invites and wishlists unlock, and everyone is emailed. You can draw again later.${revealedWarning()}`)) return;
    try {
      await api(`/parties/${id}/reopen`,{method:"POST"});
      setMatch(null); setRecipientWishes([]);
      setMessage("The draw was cancelled and the party is open again."); await load();
    } catch (e) { setMessage(e instanceof Error ? e.message : "Reopen failed"); }
  }
  async function reveal() {
    try {
      const result = await api<{recipient:{name:string; avatar_url:string|null}}>(`/parties/${id}/assignments/me`);
      setMatch(result.recipient);
      setRecipientWishes(await api<Wish[]>(`/parties/${id}/assignments/me/wishlist`));
    } catch (e) { setMessage(e instanceof Error ? e.message : "Your assignment is not available yet"); }
  }
  async function addWish(event:React.FormEvent) {
    event.preventDefault();
    setSavingWish(true); setWishError("");
    try {
      await api(`/parties/${id}/wishlist`,{method:"POST",body:JSON.stringify({
        title,description:description||null,estimated_price:price?Number(price):null,
        product_url:url||null,priority:Number(priority)
      })});
      setTitle(""); setDescription(""); setPrice(""); setUrl(""); setPriority("3");
      setWishes(await api<Wish[]>(`/parties/${id}/wishlist/me`));
      setAdding(false);
    } catch (e) { setWishError(e instanceof Error ? e.message : "Could not add wish"); }
    finally { setSavingWish(false); }
  }
  function closeAdd() { setAdding(false); setWishError(""); }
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
  async function shareInvite() {
    const text = `You're invited to "${party?.name}" on MerryMatch! Join our Secret Santa:`;
    if (typeof navigator.share === "function") {
      try { await navigator.share({ title: `${party?.name} · Secret Santa`, text, url: invite }); return; }
      catch (e) { if (e instanceof DOMException && e.name === "AbortError") return; }
    }
    setShowShareOptions(current => !current);
  }
  const shareText = encodeURIComponent(`You're invited to "${party?.name}" on MerryMatch! Join our Secret Santa: ${invite}`);

  if (!party) return <main className="container"><header className="nav"><Link className="brand" href="/">Merry<span>Match</span> 🎁</Link><UserMenu/></header><p>{message || "Loading…"}</p></main>;
  return <main className="container">
    <header className="nav"><Link className="brand" href="/">Merry<span>Match</span> 🎁</Link><UserMenu/></header>
    <section style={{padding:"38px 0"}}>
      <div className="eyebrow">Your Secret Santa party</div><h1 style={{fontSize:46}}>{party.name}</h1>
      <p className="muted">📅 {party.event_date} · 🎁 Suggested budget {party.currency} {party.suggested_budget} · {party.member_count} participants</p>
      <div className="grid" style={{marginTop:24}}>
        {party.my_role === "ADMIN" && <div className="panel">
          <h3>Invite your friends</h3><p className="muted">Create a private link to share.</p>
          <button className="button" onClick={makeInvite}>Generate invite link</button>
          {invite && <div className="field"><input readOnly value={invite}/>
            <div style={{display:"flex",gap:8}}>
              <button className="button secondary" style={{flex:1}} onClick={copyInvite}>Copy link</button>
              <button className="button" style={{flex:1}} onClick={shareInvite}>Share link</button>
            </div>
            {showShareOptions && <div style={{display:"flex",gap:8,flexWrap:"wrap"}}>
              <a className="pill" href={`https://wa.me/?text=${shareText}`} target="_blank" rel="noopener noreferrer">WhatsApp</a>
              <a className="pill" href={`https://t.me/share/url?url=${encodeURIComponent(invite)}&text=${encodeURIComponent(`Join "${party.name}" on MerryMatch`)}`} target="_blank" rel="noopener noreferrer">Telegram</a>
              <a className="pill" href={`mailto:?subject=${encodeURIComponent(`${party.name} · Secret Santa invite`)}&body=${shareText}`}>Email</a>
            </div>}
          </div>}
        </div>}
        <div className="panel">
          <h3>Secret Santa draw</h3><p className="muted">Only the party admin can start the draw. Each person sees only their own match.</p>
          {party.status === "DRAWN" ? <button className="button" onClick={reveal}>Reveal my person</button>
            : party.my_role === "ADMIN" ? <button className="button" onClick={draw}>Draw Secret Santa</button>
            : <span className="pill">Waiting for admin to draw</span>}
          {party.status === "DRAWN" && party.reshuffle_count > 0 && <p className="muted" style={{fontSize:13}}>🔀 Draw reshuffled {party.reshuffle_count} {party.reshuffle_count === 1 ? "time" : "times"} by the admin.</p>}
          {party.status === "DRAWN" && party.my_role === "ADMIN" && <div style={{marginTop:14,paddingTop:14,borderTop:"1px solid #eeeae1"}}>
            <p className="muted" style={{fontSize:13,margin:"0 0 8px"}}>Admin tools · {party.revealed_count ?? 0} of {party.member_count} have revealed their match</p>
            <div className="row" style={{gap:8}}>
              {party.member_count >= 3 && <button className="button secondary" onClick={reshuffle}>🔀 Reshuffle</button>}
              <button className="button secondary" onClick={reopen}>↩ Reopen party</button>
            </div>
            {party.member_count < 3 && <p className="muted" style={{fontSize:13}}>Reshuffle needs 3+ people: with 2 there is only one possible draw.</p>}
          </div>}
          {match && <div className="success" style={{marginTop:14}}><div className="row" style={{gap:10}}><Avatar user={match} size={44}/><span>🎁 You're gifting: <strong>{match.name}</strong></span></div>
            <h4>Their wishlist</h4>
            {recipientWishes.length ? <div className="wish-list">{recipientWishes.map(w => <WishCard key={w.id} wish={w} currency={party.currency}/>)}</div>
              : <p className="muted">No wishlist items yet.</p>}
          </div>}
        </div>
      </div>
      <div className="grid" style={{marginTop:18}}>
        <div className="panel">
          <div className="panel-head"><h2>My wishlist</h2>
            {party.status !== "DRAWN" && wishes.length < party.max_wishes && <button className="add-button" aria-label="Add a wish" title="Add a wish" onClick={() => setAdding(true)}>+</button>}
          </div>
          <p className="muted" style={{margin:"6px 0 0"}}>Only your assigned Secret Santa can see these wishes after the draw. {wishes.length}/{party.max_wishes} added.</p>
          {wishes.length ? <div className="wish-list">{wishes.map(w => <WishCard key={w.id} wish={w} currency={party.currency}
              onRemove={party.status !== "DRAWN" ? () => removeWish(w.id) : undefined}/>)}</div>
            : <div className="empty-wish"><div style={{fontSize:30}}>🎁</div><p className="muted" style={{margin:"6px 0 0"}}>{party.status === "DRAWN" ? "No wishes were added." : "No wishes yet. Tap + to add your first gift idea."}</p></div>}
          {party.status === "DRAWN" && <p className="muted">Your wishlist is locked after the draw.</p>}
          {party.status !== "DRAWN" && wishes.length >= party.max_wishes && <p className="muted" style={{fontSize:13}}>You've reached the limit of {party.max_wishes} wishes. Remove one to add another.</p>}
          {adding && <Modal title="Add a wish" onClose={closeAdd}>
            <form onSubmit={addWish}>
              <div className="field"><label htmlFor="wish-title">Gift idea</label><input id="wish-title" required maxLength={160} value={title} onChange={e=>setTitle(e.target.value)} placeholder="What would you love?"/></div>
              <div className="field"><label htmlFor="wish-desc">Description (optional)</label><textarea id="wish-desc" maxLength={2000} value={description} onChange={e=>setDescription(e.target.value)} rows={2} placeholder="Size, colour, model…"/></div>
              <div className="row" style={{gap:12,alignItems:"flex-start"}}>
                <div className="field" style={{flex:1,minWidth:150}}><label htmlFor="wish-price">Estimated price (optional)</label><input id="wish-price" type="number" min="1" value={price} onChange={e=>setPrice(e.target.value)}
                  placeholder={`Budget: up to ${party.currency} ${party.suggested_budget}`}/>
                  {price && Number(price) > party.suggested_budget && <span className="muted" style={{fontSize:13,color:"#a8641f"}}>Above the suggested budget of {party.currency} {party.suggested_budget}.</span>}</div>
                <div className="field" style={{width:120}}><label htmlFor="wish-prio">Priority</label><select id="wish-prio" value={priority} onChange={e=>setPriority(e.target.value)}><option value="1">Low</option><option value="3">Medium</option><option value="5">High</option></select></div>
              </div>
              <div className="field"><label htmlFor="wish-url">Product link (optional)</label><input id="wish-url" type="url" value={url} onChange={e=>setUrl(e.target.value)} placeholder="https://…"/></div>
              {wishError && <p className="error">{wishError}</p>}
              <div className="row" style={{justifyContent:"flex-end",gap:8}}>
                <button type="button" className="button secondary" onClick={closeAdd}>Cancel</button>
                <button className="button" disabled={savingWish}>{savingWish ? "Adding…" : "Add to wishlist"}</button>
              </div>
            </form>
          </Modal>}
        </div>
        <div className="panel"><h2>Participants</h2>
          {members.map(m => <div className="row" key={m.member_id} style={{padding:"10px 0",borderBottom:"1px solid #eee"}}><Avatar user={m} size={32}/><strong>{m.name}</strong>{m.role==="ADMIN"&&<span className="pill">Admin</span>}</div>)}
        </div>
      </div>
      {message && <p className="success">{message}</p>}
    </section>
  </main>;
}
