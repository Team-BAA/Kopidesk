"""Preview the current stored brief as an email, or send one copy via Gmail."""

import argparse
import os
import smtplib
import ssl
from email.errors import HeaderParseError
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import format_datetime, localtime, make_msgid
from html import escape
from urllib.parse import urlencode, urlsplit, urlunsplit
from zoneinfo import ZoneInfo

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
    day = brief.run_at.astimezone(ZoneInfo("Asia/Kuala_Lumpur")).strftime("%d %B %Y")
    title = " ".join(brief.desk_name.splitlines())
    plain = [title, day]
    html = [
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"></head>'
        '<body style="margin:16px;font:16px/1.5 Arial,sans-serif;color:#202423;max-width:640px">',
        f'<h1>{escape(title)}</h1><p>{day}</p>',
    ]
    if not brief.stories:
        plain.append("No stories in this edition.")
        html.append("<p>No stories in this edition.</p>")
    for story in brief.stories:
        headline = story.headline.text
        status = f"{story.label.capitalize()} · {story.checked_claim_count} of {len(story.claims)} claims checked"
        plain.extend([headline, status, *(line.text for line in story.summary)])
        html.extend([f"<h2>{escape(headline)}</h2>", f"<p><strong>{status}</strong></p>"])
        html.extend(f"<p>{escape(line.text)}</p>" for line in story.summary)
    plain.append(f"Open the desk in KopiDesk: {url}")
    html.append(f'<p><a href="{escape(url, quote=True)}">Open the desk in KopiDesk</a></p></body></html>')
    message = EmailMessage()
    message["Subject"] = f"KopiDesk | {title} | {day}"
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


def send_once(store: BriefStore, brief: Brief, message: EmailMessage) -> None:
    sender = mailbox("KOPIDESK_GMAIL_ADDRESS")
    recipient = mailbox("KOPIDESK_EMAIL_TO")
    password = setting("KOPIDESK_GMAIL_APP_PASSWORD")
    message["From"], message["To"] = sender, recipient
    message["Date"] = format_datetime(localtime())
    message["Message-ID"] = make_msgid()
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20, context=ssl.create_default_context()) as smtp:
        smtp.login(sender.addr_spec, password)
        if not store.reserve_email(brief, recipient.addr_spec):
            raise ValueError("Already attempted this edition for this recipient. Check the sender's Sent folder.")
        try:
            smtp.send_message(message, from_addr=sender.addr_spec, to_addrs=[recipient.addr_spec])
        except (smtplib.SMTPSenderRefused, smtplib.SMTPRecipientsRefused, smtplib.SMTPDataError):
            # Gmail explicitly rejected the message. An ambiguous disconnect keeps the reservation.
            store.release_email(brief, recipient.addr_spec)
            raise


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
            send_once(store, brief, message)
            print("Gmail accepted the brief for delivery.")
        else:
            print(message.get_body(preferencelist=("html",)).get_content())
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
