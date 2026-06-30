"""
Liest Suchauftrag-Benachrichtigungsmails (ImmoScout24, Immowelt, ...) per IMAP
aus deinem Gmail-Postfach aus. Das ist KEIN Scraping der Portale, sondern reines
Auslesen deiner eigenen, bereits zugestellten E-Mails - rechtlich unkritisch.

Voraussetzung:
1. Auf immobilienscout24.de / immowelt.de einen Suchauftrag mit E-Mail-Benachrichtigung
   anlegen (mit genau den Kriterien, die du willst).
2. In Gmail ein App-Passwort für IMAP erstellen (https://myaccount.google.com/apppasswords),
   getrennt vom SMTP-App-Passwort, das du schon für den News-Digest nutzt - oder dasselbe,
   wenn es volle Mail-Rechte hat.
3. Secrets in GitHub Actions: GMAIL_IMAP_USER, GMAIL_IMAP_APP_PASSWORD

Das HTML-Parsing der Alert-Mails ist best-effort, da ImmoScout24/Immowelt ihre
E-Mail-Templates ohne Vorwarnung ändern können. Falls eine Mail nicht sauber geparst
werden kann, wird sie mit Titel/Link aber ohne Preis/Größe weitergereicht, statt
verworfen - du bekommst sie dann trotzdem zur Sichtung, nur ohne KI-Bewertung der Zahlen.
"""
import imaplib
import email
import re
import logging
from email.header import decode_header
from bs4 import BeautifulSoup
from listing import Listing

logger = logging.getLogger(__name__)

PRICE_RE = re.compile(r"(\d{1,3}(?:[.,]\d{3})*)\s*€")
SIZE_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*m²")
ROOMS_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*Zimmer")


def _decode(value: str) -> str:
    parts = decode_header(value)
    return "".join(
        (p.decode(enc or "utf-8", errors="ignore") if isinstance(p, bytes) else p)
        for p, enc in parts
    )


def _source_from_sender(sender: str) -> str:
    if "immobilienscout24" in sender:
        return "immoscout24"
    if "immowelt" in sender:
        return "immowelt"
    return "email_alert"


def _extract_listings_from_html(html: str, source: str) -> list[Listing]:
    soup = BeautifulSoup(html, "html.parser")
    listings = []

    # Heuristik: jeder Link auf eine Objekt-Detailseite ist ein Kandidat.
    # ImmoScout24-Detail-URLs enthalten "/expose/", Immowelt "/expose/" ebenfalls häufig.
    seen_urls = set()
    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"]
        if "expose" not in href.lower():
            continue
        if href in seen_urls:
            continue
        seen_urls.add(href)

        # Text-Kontext: nimm den Text des Links selbst plus den umgebenden Block,
        # um Preis/Größe/Zimmer in der Nähe zu finden.
        context_block = a_tag.find_parent(["table", "div"]) or a_tag
        context_text = context_block.get_text(separator=" ", strip=True)
        link_text = a_tag.get_text(separator=" ", strip=True)

        price_match = PRICE_RE.search(context_text)
        size_match = SIZE_RE.search(context_text)
        rooms_match = ROOMS_RE.search(context_text)

        listing_id_match = re.search(r"expose/(\d+)", href)
        listing_id = listing_id_match.group(1) if listing_id_match else href

        listings.append(Listing(
            source=source,
            listing_id=listing_id,
            title=link_text[:200] if link_text else "Neues Angebot",
            url=href,
            price_eur=float(price_match.group(1).replace(".", "").replace(",", ".")) if price_match else None,
            size_qm=float(size_match.group(1).replace(",", ".")) if size_match else None,
            rooms=float(rooms_match.group(1).replace(",", ".")) if rooms_match else None,
            description=context_text[:500],
        ))

    return listings


def fetch_email_alert_listings(
    imap_host: str,
    imap_port: int,
    imap_user: str,
    imap_app_password: str,
    sender_filters: list[str],
    lookback_hours: int = 26,
) -> list[Listing]:
    listings: list[Listing] = []

    try:
        conn = imaplib.IMAP4_SSL(imap_host, imap_port)
        conn.login(imap_user, imap_app_password)
    except Exception as exc:
        logger.error("IMAP-Login fehlgeschlagen: %s", exc)
        return listings

    try:
        conn.select("INBOX")
        # IMAP SINCE filtert nur nach Datum (Tagesgranularität), daher zusätzlich
        # im Code nach Uhrzeit grob filtern, falls nötig - hier erstmal Datum-Filter.
        import datetime
        since_date = (datetime.datetime.utcnow() - datetime.timedelta(hours=lookback_hours)).strftime("%d-%b-%Y")

        for sender in sender_filters:
            status, data = conn.search(None, f'(SINCE "{since_date}" FROM "{sender}")')
            if status != "OK":
                continue
            for msg_id in data[0].split():
                status, msg_data = conn.fetch(msg_id, "(RFC822)")
                if status != "OK":
                    continue
                msg = email.message_from_bytes(msg_data[0][1])
                source = _source_from_sender(sender)

                html_body = None
                if msg.is_multipart():
                    for part in msg.walk():
                        if part.get_content_type() == "text/html":
                            html_body = part.get_payload(decode=True).decode(
                                part.get_content_charset() or "utf-8", errors="ignore"
                            )
                            break
                else:
                    if msg.get_content_type() == "text/html":
                        html_body = msg.get_payload(decode=True).decode(
                            msg.get_content_charset() or "utf-8", errors="ignore"
                        )

                if html_body:
                    listings.extend(_extract_listings_from_html(html_body, source))
    finally:
        conn.logout()

    logger.info("E-Mail-Alerts: %d Listings gefunden", len(listings))
    return listings
