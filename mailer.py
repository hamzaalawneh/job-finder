"""Build the digest email and send it through Gmail (SMTP).

Needs three environment variables (never saved in the code):
  GMAIL_USER          the Gmail account that sends the email
  GMAIL_APP_PASSWORD  an app password for that account (not its normal password)
  TO_EMAIL            the address that receives the digest
"""
import html
import os
import smtplib
from email.message import EmailMessage


def build_digest(new_jobs, statuses, today):
    """Return (subject, text_body, html_body). statuses is a list of one-line strings."""
    n = len(new_jobs)
    subject = f"Job digest {today}: {n} new job{'s' if n != 1 else ''}"

    text_lines = []
    html_parts = []
    if n:
        html_parts.append("<h2>New Riyadh roles</h2>")
        for j in new_jobs:
            posted = j["posted"] or "date unknown"
            text_lines.append(
                f"- {j['title']} | {j['company']} | {j['location']} | {posted}\n  {j['url']}"
            )
            html_parts.append(
                f"<p><b>{html.escape(j['title'])}</b><br>"
                f"{html.escape(j['company'])} &middot; {html.escape(j['location'])}"
                f" &middot; posted {html.escape(posted)}<br>"
                f"<a href=\"{html.escape(j['url'], quote=True)}\">Open posting</a></p>"
            )
    else:
        text_lines.append("No new matching jobs today.")
        html_parts.append("<p>No new matching jobs today.</p>")

    text_lines += ["", "Sources:"] + [f"  {s}" for s in statuses]
    html_parts.append("<hr><p><small>Sources:<br>")
    html_parts.append("<br>".join(html.escape(s) for s in statuses))
    html_parts.append("</small></p>")
    return subject, "\n".join(text_lines), "".join(html_parts)


def send_email(subject, text_body, html_body):
    """Send the email. Raises an error if anything goes wrong."""
    user = os.environ.get("GMAIL_USER")
    password = os.environ.get("GMAIL_APP_PASSWORD")
    to_email = os.environ.get("TO_EMAIL")
    if not (user and password and to_email):
        raise RuntimeError(
            "Set GMAIL_USER, GMAIL_APP_PASSWORD and TO_EMAIL before sending."
        )

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = user
    msg["To"] = to_email  # the only recipient; the job never emails anyone else
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")

    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as server:
        server.login(user, password)
        server.send_message(msg)
