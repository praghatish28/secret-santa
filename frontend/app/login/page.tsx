"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { API, api } from "../lib/api";

type Mode = "signup" | "login";

function safeNext(raw: string | null) {
  return raw && raw.startsWith("/") && !raw.startsWith("//") ? raw : "/";
}

export default function LoginPage() {
  const [next, setNext] = useState("/");
  const [mode, setMode] = useState<Mode>("signup");
  const [step, setStep] = useState<"details" | "code">("details");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    setNext(safeNext(params.get("next")));
    if (params.get("mode") === "login") setMode("login");
    // Already signed in? Go straight on.
    api("/auth/me").then(() => window.location.replace(safeNext(params.get("next")))).catch(() => {});
  }, []);

  function switchMode(m: Mode) { setMode(m); setStep("details"); setError(""); setInfo(""); setCode(""); }

  async function sendCode(event?: React.FormEvent) {
    event?.preventDefault();
    setBusy(true); setError(""); setInfo("");
    try {
      await api("/auth/email/start", { method: "POST", body: JSON.stringify(mode === "signup" ? { email, mode, name } : { email, mode }) });
      setStep("code"); setCode(""); setInfo(`We sent a 6-digit code to ${email}. It expires in 10 minutes.`);
    } catch (e) {
      const message = e instanceof Error ? e.message : "Could not send the code";
      setError(message);
    } finally { setBusy(false); }
  }

  async function verify(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true); setError("");
    try {
      await api("/auth/email/verify", { method: "POST", body: JSON.stringify({ email, code }) });
      window.location.replace(next);
    } catch (e) { setError(e instanceof Error ? e.message : "Could not verify the code"); setBusy(false); }
  }

  const googleHref = `${API}/auth/google?next=${encodeURIComponent(next)}`;

  return <main className="container">
    <header className="nav"><Link className="brand" href="/">Merry<span>Match</span> 🎁</Link></header>
    <section className="panel auth-card">
      <div style={{ textAlign: "center" }}>
        <div style={{ fontSize: 44 }}>🎄</div>
        <h1 style={{ fontSize: 34, margin: "6px 0 4px" }}>{mode === "signup" ? "Join MerryMatch" : "Welcome back"}</h1>
        <p className="muted" style={{ margin: 0 }}>{mode === "signup" ? "Create your account to start or join a party." : "Log in to see your parties."}</p>
      </div>

      <a className="google-button" href={googleHref}>
        <svg width="18" height="18" viewBox="0 0 48 48" aria-hidden="true"><path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z"/><path fill="#FF3D00" d="M6.3 14.7l6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z"/><path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z"/><path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z"/></svg>
        Continue with Google
      </a>
      <div className="divider"><span>or use your email</span></div>

      <div className="tabs" role="tablist">
        <button role="tab" aria-selected={mode === "signup"} className={mode === "signup" ? "active" : ""} onClick={() => switchMode("signup")}>Sign up</button>
        <button role="tab" aria-selected={mode === "login"} className={mode === "login" ? "active" : ""} onClick={() => switchMode("login")}>Log in</button>
      </div>

      {step === "details" ? <form onSubmit={sendCode}>
        {mode === "signup" && <div className="field"><label htmlFor="name">Full name <span className="req">*</span></label>
          <input id="name" required minLength={2} maxLength={160} autoComplete="name" value={name} onChange={e => setName(e.target.value)} placeholder="e.g. Asha Kumar" /></div>}
        <div className="field"><label htmlFor="email">Email <span className="req">*</span></label>
          <input id="email" type="email" required autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} placeholder="you@example.com" /></div>
        {error && <p className="error">{error}</p>}
        <button className="button" style={{ width: "100%" }} disabled={busy}>{busy ? "Sending…" : "Email me a code"}</button>
        <p className="muted" style={{ fontSize: 13, textAlign: "center" }}>No password needed: we&apos;ll email you a one-time code.</p>
      </form> : <form onSubmit={verify}>
        {info && <p className="success" style={{ fontSize: 14 }}>{info}</p>}
        <div className="field"><label htmlFor="code">6-digit code</label>
          <input id="code" className="code-input" inputMode="numeric" autoComplete="one-time-code" pattern="\d{6}" maxLength={6} required autoFocus
            value={code} onChange={e => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))} placeholder="••••••" /></div>
        {error && <p className="error">{error}</p>}
        <button className="button" style={{ width: "100%" }} disabled={busy || code.length !== 6}>{busy ? "Checking…" : mode === "signup" ? "Create account" : "Log in"}</button>
        <div className="row" style={{ justifyContent: "space-between", marginTop: 12, fontSize: 14 }}>
          <button type="button" className="link-button" onClick={() => { setStep("details"); setError(""); setInfo(""); }}>← Change email</button>
          <button type="button" className="link-button" disabled={busy} onClick={() => sendCode()}>Resend code</button>
        </div>
      </form>}
    </section>
  </main>;
}
