"use client";
import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api } from "../../lib/api";
import UserMenu from "../../components/UserMenu";

export default function NewParty() {
  const router = useRouter();
  const [name, setName] = useState("Friends Secret Santa");
  const [description, setDescription] = useState("");
  const [date, setDate] = useState("");
  const [budget, setBudget] = useState("2000");
  const [currency, setCurrency] = useState("INR");
  const [wishes, setWishes] = useState("5");
  const [maxMembers, setMaxMembers] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault(); setBusy(true); setError("");
    try {
      const party = await api<{id:string}>("/parties", { method:"POST", body:JSON.stringify({
        name, description:description || null, event_date:date, suggested_budget:Number(budget),
        currency, max_wishes:Number(wishes), max_members:maxMembers ? Number(maxMembers) : null,
      })});
      router.push(`/party/${party.id}`);
    } catch (e) { setError(e instanceof Error ? e.message : "Could not create party"); }
    finally { setBusy(false); }
  }

  return <main className="container"><header className="nav"><Link className="brand" href="/">Merry<span>Match</span> 🎁</Link><UserMenu/></header>
    <section style={{maxWidth:680,margin:"42px auto"}}><div className="eyebrow">Start something joyful</div><h1 style={{fontSize:44}}>Create your party</h1>
      <p className="muted">Your suggested budget is a guideline, not a spending restriction.</p>
      <form className="panel" onSubmit={submit}>
        <div className="field"><label htmlFor="party-name">Party name</label><input id="party-name" required minLength={2} maxLength={120} value={name} onChange={e=>setName(e.target.value)}/></div>
        <div className="field"><label htmlFor="party-desc">Description (optional)</label><textarea id="party-desc" rows={3} value={description} onChange={e=>setDescription(e.target.value)}/></div>
        <div className="field"><label htmlFor="party-date">Party date</label><input id="party-date" type="date" required value={date} onChange={e=>setDate(e.target.value)}/></div>
        <div className="grid"><div className="field"><label htmlFor="party-budget">Suggested budget</label><input id="party-budget" type="number" min="1" required value={budget} onChange={e=>setBudget(e.target.value)}/></div>
          <div className="field"><label htmlFor="party-currency">Currency</label><select id="party-currency" value={currency} onChange={e=>setCurrency(e.target.value)}>{["INR","EUR","USD","GBP","AUD"].map(x=><option key={x}>{x}</option>)}</select></div></div>
        <div className="grid"><div className="field"><label htmlFor="party-wishes">Maximum wishes per person</label><input id="party-wishes" type="number" min="1" max="20" value={wishes} onChange={e=>setWishes(e.target.value)}/></div>
          <div className="field"><label htmlFor="party-max">Maximum participants (optional)</label><input id="party-max" type="number" min="2" max="500" value={maxMembers} onChange={e=>setMaxMembers(e.target.value)} placeholder="No limit"/></div></div>
        {error && <p className="error">{error}</p>}<button className="button" disabled={busy}>{busy ? "Creating…" : "Create Secret Santa party"}</button>
      </form>
    </section>
  </main>;
}
