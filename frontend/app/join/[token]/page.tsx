"use client";
import { use, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api } from "../../lib/api";
import UserMenu from "../../components/UserMenu";

type Invite = { party_id: string; party_name: string; event_date: string; suggested_budget: number; currency: string };

export default function Join({ params }: { params: Promise<{ token: string }> }) {
  const { token } = use(params);
  const [invite, setInvite] = useState<Invite | null>(null);
  const [error, setError] = useState("");
  const [signedIn, setSignedIn] = useState(false);
  const [busy, setBusy] = useState(false);
  const router = useRouter();

  useEffect(() => {
    api<Invite>(`/invitations/${encodeURIComponent(token)}`).then(setInvite).catch(e => setError(e.message));
    api("/auth/me").then(() => setSignedIn(true)).catch(() => setSignedIn(false));
  }, [token]);

  async function join() {
    setBusy(true);
    try {
      const result = await api<{ party_id: string }>(`/invitations/${encodeURIComponent(token)}/join`, { method: "POST" });
      router.push(`/party/${result.party_id}`);
    } catch (e) { setError(e instanceof Error ? e.message : "Could not join"); }
    finally { setBusy(false); }
  }

  return <main className="container"><header className="nav"><Link className="brand" href="/">Merry<span>Match</span> 🎁</Link>{signedIn && <UserMenu/>}</header>
    <section className="panel" style={{maxWidth:560,margin:"70px auto"}}><div style={{fontSize:58}}>🎄</div><div className="eyebrow">You've been invited</div>
      {invite ? <><h1 style={{fontSize:40}}>{invite.party_name}</h1><p className="muted">Party date: {invite.event_date}</p><p className="muted">Suggested budget: {invite.currency} {invite.suggested_budget}</p>
        {signedIn ? <button className="button" disabled={busy} onClick={join}>{busy ? "Joining…" : "Join this party"}</button>
          : <Link className="button" href={`/login?next=${encodeURIComponent(`/join/${token}`)}`}>Sign in or sign up to join</Link>}</>
        : <p className="muted">{error || "Checking invitation…"}</p>}
      {error && <p className="error">{error}</p>}
    </section>
  </main>;
}
