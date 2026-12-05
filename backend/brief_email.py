"""Preview the current stored brief as an email, or send one copy via Resend."""

import argparse
import hashlib
import json
import os
from email.errors import HeaderParseError
from email.headerregistry import Address
from email.message import EmailMessage
from html import escape
from urllib.parse import urlencode, urlsplit, urlunsplit
from zoneinfo import ZoneInfo

import urllib3

from backend.models import Brief
from backend.storage import BriefStore, database_path


def setting(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ValueError(f"Set {name} in .env.")
    return value


def render_email(brief: Brief, base_url: str) -> EmailMessage:
    parts = urlsplit(base_url)
    if (parts.scheme not in {"http", "https"} or not parts.hostname or parts.username is not None
            or parts.path not in {"", "/"} or parts.query or parts.fragment):
        raise ValueError("KOPIDESK_PUBLIC_URL must be the app's HTTP or HTTPS origin.")
    url = urlunsplit((parts.scheme, parts.netloc, "/", urlencode({"desk": brief.desk_id}), ""))
    title = " ".join(brief.desk_name.splitlines())
    local_day = brief.run_at.astimezone(ZoneInfo("Asia/Kuala_Lumpur"))
    display_day = f"{local_day.day} {local_day:%b %Y}"
    count = len(brief.stories)
    summary = (f"{count} {'story' if count == 1 else 'stories'} · "
               f"{len(brief.corrections)} corrected before publishing · {brief.funnel.sources} sources")
    edition = {"outage_test": "Test edition · Simulated outage",
               "planted_error_test": "Test edition · Planted error"}.get(brief.kind)
    plain = ["KopiDesk", title, display_day, summary]
    if edition:
        plain.append(edition)
    html = [
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"></head>'
        '<body style="margin:16px auto;padding:0 16px;font:16px/1.5 Arial,sans-serif;color:#202423;max-width:640px">',
        '<div style="border-bottom:3px solid #202423;color:#ad2d18;font:bold 24px Georgia,serif;padding:8px 0">KopiDesk</div>',
        f'<header style="font-family:Georgia,serif"><h1>{escape(title)}</h1></header><p>{display_day}</p>',
        f'<p>{summary}</p>',
    ]
    if edition:
        html.append(f'<p style="color:#724600"><strong>{edition}</strong></p>')
    if not brief.stories:
        plain.append("No stories in this edition.")
        html.append("<p>No stories in this edition.</p>")
    for story in brief.stories:
        headline = story.headline.text
        checked = story.checked_claim_count
        count_text = f"{checked} of {len(story.claims)} claims checked"
        label = story.label.capitalize()
        if not checked:
            glyph, color, border = "✗", "#972d20", "dashed"
        elif checked == len(story.claims):
            glyph, color, border = "✓", "#245d41", "solid"
        else:
            glyph, color, border = "!", "#724600", "solid"
        plain.extend([headline, f"{label} · {glyph} {count_text}", *(line.text for line in story.summary)])
        html.extend([f'<h2 style="font: bold 20px/1.2 Georgia,serif;margin:24px 0 8px">{escape(headline)}</h2>',
                     f'<strong>{label}</strong> · '
                     f'<span style="font-size:14px;color:{color};border:1px {border} {color};padding:2px 6px">'
                     f'{glyph} {count_text}</span>'])
        html.extend(f"<p>{escape(line.text)}</p>" for line in story.summary)
    plain.append(f"Open the desk in KopiDesk: {url}")
    html.append('<table role="presentation" cellpadding="0" cellspacing="0"><tr><td bgcolor="#202423">'
                f'<a href="{escape(url, quote=True)}" style="display:inline-block;padding:12px 18px;color:white;'
                'font-weight:bold;text-decoration:none">Open the desk in KopiDesk</a></td></tr></table></body></html>')
    message = EmailMessage()
    message["Subject"] = f"KopiDesk | {title} | {local_day:%d %B %Y}"
    message.set_content("\n\n".join(plain))
    message.add_alternative("\n".join(html), subtype="html")
    return message


def mailbox(name: str) -> Address:
    try:
        address = Address(addr_spec=setting(name))
    except (HeaderParseError, ValueError):
        raise ValueError(f"Set {name} to one email address in .env.") from None
    if not address.username or not address.domain:
        raise ValueError(f"Set {name} to one email address in .env.")
    return address


def send_once(store: BriefStore, brief: Brief, message: EmailMessage) -> str:
    sender = mailbox("KOPIDESK_EMAIL_FROM").addr_spec
    recipient = mailbox("KOPIDESK_EMAIL_TO").addr_spec
    api_key = setting("RESEND_API_KEY")
    payload = {
        "from": sender, "to": [recipient], "subject": str(message["Subject"]),
        "html": message.get_body(preferencelist=("html",)).get_content(),
        "text": message.get_body(preferencelist=("plain",)).get_content(),
    }
    identity = json.dumps([brief.desk_id, brief.kind, brief.id, recipient]).encode()
    headers = {"Authorization": f"Bearer {api_key}", "Idempotency-Key": hashlib.sha256(identity).hexdigest(),
               "User-Agent": "KopiDesk/1.0"}
    if not store.reserve_email(brief, recipient):
        raise ValueError("Already attempted this edition for this recipient. Check the delivery logs.")

    try:
        response = urllib3.request("POST", "https://api.resend.com/emails", json=payload,
                                   headers=headers, timeout=20, retries=False, redirect=False)
    except urllib3.exceptions.ConnectTimeoutError:
        store.release_email(brief, recipient)
        raise ValueError("Could not connect to Resend. Retry when the connection is available.") from None
    except urllib3.exceptions.HTTPError:
        raise ValueError("Delivery status unknown. Check the Resend email logs.") from None
    if 400 <= response.status < 500 and response.status not in {408, 409}:
        store.release_email(brief, recipient)
        raise ValueError(f"Resend rejected the request (HTTP {response.status}). Check the API logs before retrying.")
    if 200 <= response.status < 300:
        try:
            data = response.json()
        except ValueError:
            data = None
        if isinstance(data, dict) and isinstance(data.get("id"), str) and data["id"].strip():
            return data["id"]
    raise ValueError(f"Delivery status unknown (HTTP {response.status}). Check the Resend email logs.")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("desk_id")
    parser.add_argument("--send", action="store_true", help="Send to the configured demo recipient.")
    args = parser.parse_args(argv)
    store = BriefStore(database_path())
    brief = store.current_brief(args.desk_id)
    if brief is None:
        parser.error("No stored brief for this desk.")
    try:
        message = render_email(brief, setting("KOPIDESK_PUBLIC_URL"))
        if args.send:
            email_id = send_once(store, brief, message)
            print(f"Resend accepted the brief for delivery (email ID {email_id}).")
        else:
            print(message.get_body(preferencelist=("html",)).get_content())
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
