"""
Liest Kleinanzeigen.de RSS-Suchfeeds aus und wandelt die Treffer in Listing-Objekte um.

WICHTIG: Kleinanzeigen ändert gelegentlich Markup/Feld-Bezeichnungen. Die Regex-Parser
hier sind best-effort. Falls Preis/Größe/Zimmer nicht erkannt werden, kommen sie als
None zurück und das Listing wird trotzdem (ohne Kriterien-Filterung auf dieses Feld)
weitergereicht statt verworfen.

So bekommst du eine Such-URL für ein Feed:
1. Auf kleinanzeigen.de eine Suche mit allen gewünschten Filtern durchführen
   (Ort, Preis, Kategorie "Wohnungen"/"Häuser", Miete/Kauf).
2. In der Browser-Adressleiste "/s-" durch "/s-rss/" ersetzen, z.B.:
   https://www.kleinanzeigen.de/s-wohnung-mieten/berlin/c203
   ->
   https://www.kleinanzeigen.de/s-rss/wohnung-mieten/berlin/c203
3. Diese URL in config.json unter kleinanzeigen.search_urls eintragen.
   Falls der Feed leer/fehlerhaft ist, im Browser die RSS-URL direkt aufrufen
   und prüfen, ob gültiges XML zurückkommt.
"""
import re
import logging
import feedparser
import requests
from listing import Listing

logger = logging.getLogger(__name__)

PRICE_RE = re.compile(r"(\d{1,3}(?:[.,]\d{3})*)\s*€")
SIZE_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*m²")
ROOMS_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*Zimmer")
ID_RE = re.compile(r"/(\d+)-(?:\d+-)?\d+$")


def _parse_number(raw: str) -> float:
    return float(raw.replace(".", "").replace(",", "."))


def _extract_id(url: str) -> str:
    match = ID_RE.search(url)
    if match:
        return match.group(1)
    return url


def _guess_deal_type(text: str) -> str:
    lowered = text.lower()
    if "miete" in lowered or "mieten" in lowered:
        return "miete"
    if "kauf" in lowered or "kaufen" in lowered:
        return "kauf"
    return None


def _guess_property_type(text: str) -> str:
    lowered = text.lower()
    if "haus" in lowered:
        return "haus"
    if "wohnung" in lowered:
        return "wohnung"
    return None


def fetch_kleinanzeigen_listings(search_urls: list[str]) -> list[Listing]:
    listings: list[Listing] = []
    headers = {"User-Agent": "Mozilla/5.0 (compatible; ImmoDigestBot/1.0)"}

    for url in search_urls:
        try:
            resp = requests.get(url, headers=headers, timeout=20)
            resp.raise_for_status()
        except requests.RequestException as exc:
            logger.warning("Konnte Kleinanzeigen-Feed nicht laden (%s): %s", url, exc)
            continue

        feed = feedparser.parse(resp.content)
        if feed.bozo:
            logger.warning("Feed-Parsing-Warnung für %s: %s", url, feed.bozo_exception)

        for entry in feed.entries:
            title = entry.get("title", "")
            summary = entry.get("summary", "") or entry.get("description", "")
            link = entry.get("link", "")
            combined = f"{title} {summary}"

            price_match = PRICE_RE.search(combined)
            size_match = SIZE_RE.search(combined)
            rooms_match = ROOMS_RE.search(combined)

            listing = Listing(
                source="kleinanzeigen",
                listing_id=_extract_id(link),
                title=title.strip(),
                url=link,
                deal_type=_guess_deal_type(combined),
                property_type=_guess_property_type(combined),
                price_eur=_parse_number(price_match.group(1)) if price_match else None,
                size_qm=_parse_number(size_match.group(1)) if size_match else None,
                rooms=_parse_number(rooms_match.group(1)) if rooms_match else None,
                location=entry.get("geo_lat") and entry.get("geo_long") or None,
                description=summary.strip(),
                published=entry.get("published", None),
            )
            listings.append(listing)

    logger.info("Kleinanzeigen: %d Listings gefunden", len(listings))
    return listings
