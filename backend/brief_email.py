"""Preview the current stored brief as an email, or send one copy via Resend."""

import argparse
import hashlib
import json
import os
import re
from email.errors import HeaderParseError
from email.headerregistry import Address
from email.message import EmailMessage
from html import escape
from typing import Literal, NamedTuple
from urllib.parse import urlencode, urlsplit, urlunsplit
from zoneinfo import ZoneInfo

import urllib3
from fastapi import APIRouter, HTTPException, Request
from pydantic import Field, field_validator

from backend.brief_translations import EditionLocale, LANGUAGES, display_copy, edition_key
from backend.models import Brief, BriefKind, Record
from backend.storage import BriefStore, EmailRateLimit, database_path

router = APIRouter()
type EmailLanguage = Literal["en"] | EditionLocale


class EmailCopy(NamedTuple):
    summary: str
    checked: str
    empty: str
    link: str
    notice: str


COPY = {
    "en": EmailCopy("{stories} {noun} · {corrections} corrected before publishing · {sources} sources",
                    "{checked} of {total} claims checked", "No stories in this edition.", "Open the desk in KopiDesk", ""),
    "ms": EmailCopy("{stories} berita · {corrections} pembetulan sebelum penerbitan · {sources} sumber",
                    "{checked} daripada {total} dakwaan telah disemak", "Tiada berita dalam edisi ini.",
                    "Buka meja berita di KopiDesk", "Terjemahan daripada ringkasan bahasa Inggeris yang telah disemak."),
    "cmn-Hans": EmailCopy("{stories} 篇报道 · 发布前更正 {corrections} 处 · {sources} 个来源",
                         "共 {total} 项陈述，已核查 {checked} 项", "本期没有报道。", "在 KopiDesk 打开简报",
                         "这是经核查的英文简报的译本。"),
    "yue-Hant": EmailCopy("{stories} 篇報道 · 發布前更正咗 {corrections} 處 · {sources} 個來源",
                         "共 {total} 項陳述，已核實 {checked} 項", "今期冇報道。", "喺 KopiDesk 開啟簡報",
                         "呢份係經過核實嘅英文簡報嘅譯本。"),
}


def setting(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ValueError(f"Set {name} in .env.")
    return value


def render_email(brief: Brief, base_url: str, language: EmailLanguage = "en") -> EmailMessage:
    parts = urlsplit(base_url)
    if (parts.scheme not in {"http", "https"} or not parts.hostname or parts.username is not None
            or parts.path not in {"", "/"} or parts.query or parts.fragment):
        raise ValueError("KOPIDESK_PUBLIC_URL must be the app's HTTP or HTTPS origin.")
    query = {"desk": brief.desk_id}
    if language != "en":
        query.update(brief=brief.id, language=language)
    url = urlunsplit((parts.scheme, parts.netloc, "/", urlencode(query), ""))
    title = " ".join(brief.desk_name.splitlines())
    local_day = brief.run_at.astimezone(ZoneInfo("Asia/Kuala_Lumpur"))
    display_day = f"{local_day.day} {local_day:%b %Y}" if language == "en" else local_day.date().isoformat()
    count = len(brief.stories)
    copy = COPY[language]
    summary = copy.summary.format(stories=count, noun="story" if count == 1 else "stories",
                                  corrections=len(brief.corrections), sources=brief.funnel.sources)
    edition = {"outage_test": "Test edition · Simulated outage",
               "planted_error_test": "Test edition · Planted error"}.get(brief.kind)
    plain = ["KopiDesk", title, display_day, summary]
    if edition:
        plain.append(edition)
    html = [
        f'<!doctype html><html lang="{language}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"></head>'
        '<body style="margin:16px auto;padding:0 16px;font:16px/1.5 Arial,sans-serif;color:#202423;max-width:640px">',
        '<div style="border-bottom:3px solid #202423;color:#ad2d18;font:bold 24px Georgia,serif;padding:8px 0">KopiDesk</div>',
        f'<header style="font-family:Georgia,serif"><h1>{escape(title)}</h1></header><p>{display_day}</p>',
        f'<p>{summary}</p>',
    ]
    if edition:
        html.append(f'<p style="color:#724600"><strong>{edition}</strong></p>')
    if copy.notice:
        html.append(f"<p>{copy.notice}</p>")
        plain.append(copy.notice)
    if not brief.stories:
        plain.append(copy.empty)
        html.append(f"<p>{copy.empty}</p>")
    for story in brief.stories:
        headline = story.headline.text
        checked = story.checked_claim_count
        count_text = copy.checked.format(checked=checked, total=len(story.claims))
        label = (story.label.capitalize() if language == "en" else
                 LANGUAGES[language].labels[("confirmed", "reported", "unconfirmed").index(story.label)])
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
    plain.append(f"{copy.link}: {url}")
    html.append('<table role="presentation" cellpadding="0" cellspacing="0"><tr><td bgcolor="#202423">'
                f'<a href="{escape(url, quote=True)}" style="display:inline-block;padding:12px 18px;color:white;'
                f'font-weight:bold;text-decoration:none">{copy.link}</a></td></tr></table></body></html>')
    message = EmailMessage()
    subject_date = local_day.strftime("%d %B %Y") if language == "en" else display_day
    message["Subject"] = f"KopiDesk | {title} | {subject_date}"
    message.set_content("\n\n".join(plain))
    message.add_alternative("\n".join(html), subtype="html")
    return message


class DuplicateEmail(ValueError):
    pass


class DeliveryError(ValueError):
    pass


def email_address(value: str) -> str:
    error = "Enter one valid email address."
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValueError(error)
    value = value.strip()
    try:
        address = Address(addr_spec=value)
    except (HeaderParseError, ValueError):
        raise ValueError(error) from None
    if not address.username or not address.domain or len(value) > 254 or address.addr_spec != value:
        raise ValueError(error)
    try:
        domain = address.domain.encode("idna").decode("ascii").lower()
    except UnicodeError:
        raise ValueError(error) from None
    if not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in domain.split(".")):
        raise ValueError(error)
    return Address(username=address.username, domain=domain).addr_spec


def mailbox(name: str) -> str:
    try:
        return email_address(setting(name))
    except ValueError:
        raise ValueError(f"Set {name} to one email address in .env.") from None


def send_once(store: BriefStore, brief: Brief, message: EmailMessage, *, recipient: str | None = None,
              language: EmailLanguage = "en") -> str:
    sender = mailbox("KOPIDESK_EMAIL_FROM")
    public_send = recipient is not None
    recipient = mailbox("KOPIDESK_EMAIL_TO") if recipient is None else email_address(recipient)
    api_key = setting("RESEND_API_KEY")
    payload = {
        "from": sender, "to": [recipient], "subject": str(message["Subject"]),
        "html": message.get_body(preferencelist=("html",)).get_content(),
        "text": message.get_body(preferencelist=("plain",)).get_content(),
    }
    identity_parts = [brief.desk_id, brief.kind, brief.id, recipient]
    if language != "en":
        identity_parts.append(language)
    identity = json.dumps(identity_parts).encode()
    headers = {"Authorization": f"Bearer {api_key}", "Idempotency-Key": hashlib.sha256(identity).hexdigest(),
               "User-Agent": "KopiDesk/1.0"}
    if not store.reserve_email(brief, recipient, language, public_send):
        raise DuplicateEmail("Already attempted this edition for this recipient. Check the delivery logs.")

    try:
        response = urllib3.request("POST", "https://api.resend.com/emails", json=payload,
                                   headers=headers, timeout=20, retries=False, redirect=False)
    except urllib3.exceptions.ConnectTimeoutError:
        store.release_email(brief, recipient, language)
        raise DeliveryError("Could not connect to Resend. Retry when the connection is available.") from None
    except urllib3.exceptions.HTTPError:
        raise DeliveryError("Delivery status unknown. Check the Resend email logs.") from None
    if 400 <= response.status < 500 and response.status not in {408, 409}:
        store.release_email(brief, recipient, language)
        raise DeliveryError(f"Resend rejected the request (HTTP {response.status}). Check the API logs before retrying.")
    if 200 <= response.status < 300:
        try:
            data = response.json()
        except ValueError:
            data = None
        if isinstance(data, dict) and isinstance(data.get("id"), str) and data["id"].strip():
            return data["id"]
    raise DeliveryError(f"Delivery status unknown (HTTP {response.status}). Check the Resend email logs.")


class SendBriefEmail(Record):
    recipient: str = Field(max_length=254)
    kind: BriefKind
    language: EmailLanguage

    @field_validator("recipient")
    @classmethod
    def single_address(cls, value: str) -> str:
        return email_address(value)


@router.post("/desks/{desk_id}/briefs/{brief_id}/email", status_code=202)
def send_brief_email(desk_id: str, brief_id: str, body: SendBriefEmail, request: Request) -> dict[str, str]:
    store = request.app.state.brief_store
    brief = store.load_brief(desk_id, brief_id, body.kind)
    if brief is None:
        raise HTTPException(404, "This stored edition is unavailable.")
    if body.language != "en":
        lines = store.translated_lines(edition_key(brief, body.language)) if brief.kind == "normal" else None
        if lines is None:
            raise HTTPException(409, "This saved translation is unavailable. Reload the brief.")
        brief = display_copy(brief, lines.__getitem__)
    try:
        message = render_email(brief, setting("KOPIDESK_PUBLIC_URL"), body.language)
        email_id = send_once(store, brief, message, recipient=body.recipient, language=body.language)
    except DuplicateEmail as exc:
        raise HTTPException(409, str(exc)) from exc
    except EmailRateLimit as exc:
        raise HTTPException(429, str(exc)) from exc
    except DeliveryError as exc:
        raise HTTPException(502, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(503, "Email sending is unavailable. Check the server email configuration.") from exc
    return {"id": email_id}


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
