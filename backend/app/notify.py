"""Email notifications. Sent from FastAPI background tasks so a mail problem never breaks a request."""
import logging
import smtplib
import ssl
from email.message import EmailMessage
from html import escape

from .config import settings

log = logging.getLogger("merrymatch.email")


def send_email(to: str, subject: str, text: str, html: str | None = None) -> None:
    if not settings.smtp_host:
        log.info("Email disabled (SMTP_HOST empty); skipped %r to %s", subject, to)
        return
    message = EmailMessage()
    message["From"] = settings.mail_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(text)
    if html:
        message.add_alternative(html, subtype="html")
    try:
        if settings.smtp_ssl:
            server = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=15, context=ssl.create_default_context())
        else:
            server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15)
        with server:
            if settings.smtp_starttls and not settings.smtp_ssl:
                server.starttls(context=ssl.create_default_context())
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(message)
    except Exception:
        log.exception("Failed to send %r to %s", subject, to)


def _party_url(party_id) -> str:
    return f"{settings.frontend_url}/party/{party_id}"


def _html(heading: str, body: str, button: str, url: str) -> str:
    return f"""<div style="font-family:Arial,sans-serif;max-width:520px;margin:auto;padding:24px;color:#20251f">
<div style="font-size:20px;font-weight:800">Merry<span style="color:#b33b35">Match</span> 🎁</div>
<h2 style="margin:22px 0 10px">{escape(heading)}</h2>
<p style="line-height:1.6;color:#4a5149">{body}</p>
<p style="margin:26px 0"><a href="{escape(url)}" style="background:#1f4936;color:#fff;padding:12px 18px;border-radius:10px;text-decoration:none;font-weight:700">{escape(button)}</a></p>
<p style="font-size:12px;color:#8a8f88">You're getting this because you're in a MerryMatch Secret Santa party.</p></div>"""


def draw_email(to: str, name: str, party_name: str, party_id, reshuffle: bool) -> None:
    url = _party_url(party_id)
    if reshuffle:
        subject = f"🔀 The draw for {party_name} was reshuffled"
        lead = f"The admin reshuffled the Secret Santa draw for <strong>{escape(party_name)}</strong>. You have a <strong>new</strong> person to gift, so your previous match no longer applies."
    else:
        subject = f"🎁 The Secret Santa draw for {party_name} is done!"
        lead = f"The Secret Santa draw for <strong>{escape(party_name)}</strong> is complete. Your match is waiting."
    text = f"Hi {name},\n\n{lead.replace('<strong>', '').replace('</strong>', '')}\n\nOpen the party to reveal who you're gifting: {url}\n\nKeep it a secret!\n— MerryMatch"
    send_email(to, subject, text, _html(f"Hi {name}!", lead + " Open the party to reveal who you're gifting — and keep it a secret!", "Reveal my person", url))


def reopen_email(to: str, name: str, party_name: str, party_id) -> None:
    url = _party_url(party_id)
    subject = f"↩ The draw for {party_name} was cancelled"
    lead = f"The admin cancelled the Secret Santa draw for <strong>{escape(party_name)}</strong> and reopened the party. Any match you saw is no longer valid; a new draw will happen later. Wishlists are editable again."
    text = f"Hi {name},\n\n{lead.replace('<strong>', '').replace('</strong>', '')}\n\nParty: {url}\n— MerryMatch"
    send_email(to, subject, text, _html(f"Hi {name},", lead, "Open the party", url))


def joined_email(to: str, admin_name: str, joiner_name: str, party_name: str, party_id, member_count: int) -> None:
    url = _party_url(party_id)
    subject = f"🎉 {joiner_name} joined {party_name}"
    lead = f"<strong>{escape(joiner_name)}</strong> accepted your invite and joined <strong>{escape(party_name)}</strong>. The party now has {member_count} participants."
    text = f"Hi {admin_name},\n\n{joiner_name} accepted your invite and joined {party_name}. The party now has {member_count} participants.\n\nParty: {url}\n— MerryMatch"
    send_email(to, subject, text, _html(f"Hi {admin_name}!", lead, "View party", url))


def login_code_email(to: str, name: str, code: str, minutes: int) -> None:
    subject = f"{code} is your MerryMatch code"
    text = (f"Hi {name},\n\nYour MerryMatch sign-in code is: {code}\n\nIt expires in {minutes} minutes. "
            "If you didn't ask for this, you can ignore this email.\n— MerryMatch")
    html = f"""<div style="font-family:Arial,sans-serif;max-width:520px;margin:auto;padding:24px;color:#20251f">
<div style="font-size:20px;font-weight:800">Merry<span style="color:#b33b35">Match</span> 🎁</div>
<h2 style="margin:22px 0 10px">Hi {escape(name)}!</h2>
<p style="line-height:1.6;color:#4a5149">Here's your sign-in code:</p>
<div style="font-size:34px;font-weight:800;letter-spacing:8px;background:#f0f3eb;color:#1f4936;border-radius:12px;padding:16px;text-align:center">{code}</div>
<p style="line-height:1.6;color:#4a5149">It expires in {minutes} minutes.</p>
<p style="font-size:12px;color:#8a8f88">If you didn't ask for this code, you can safely ignore this email.</p></div>"""
    send_email(to, subject, text, html)
