"""
Hauptscript des Immo-Digests.

Ablauf:
1. Listings aus Kleinanzeigen-RSS und E-Mail-Alerts (ImmoScout24/Immowelt) holen
2. Gegen Kriterien aus config.json filtern
3. Gegen sent_items.json Cache abgleichen (keine doppelten Benachrichtigungen)
4. Neue Treffer mit DeepSeek bewerten (Preis-Einschätzung inkl. Vergleichsobjekte)
5. HTML-Digest per Mail verschicken
6. Cache aktualisieren und zurück ins Repo committen (wie beim News-Digest)

Benötigte Umgebungsvariablen (GitHub Secrets):
- DEEPSEEK_API_KEY
- GMAIL_SMTP_USER, GMAIL_SMTP_APP_PASSWORD   (Versand)
- GMAIL_IMAP_USER, GMAIL_IMAP_APP_PASSWORD   (Lesen der Alert-Mails, falls aktiviert)
"""
import json
import logging
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from listing import Listing
from sources.kleinanzeigen import fetch_kleinanzeigen_listings
from sources.email_alerts import fetch_email_alert_listings
from evaluator import evaluate_listing
from notifier import send_digest

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("immo_digest")

CACHE_PATH = os.path.join(os.path.dirname(__file__), "sent_items.json")
CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")


def load_config() -> dict:
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def load_cache() -> set[str]:
    if not os.path.exists(CACHE_PATH):
        return set()
    with open(CACHE_PATH, "r", encoding="utf-8") as f:
        return set(json.load(f))


def save_cache(keys: set[str]) -> None:
    # Cache deckelen, damit die Datei nicht unbegrenzt wächst
    keys_list = list(keys)[-5000:]
    with open(CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(keys_list, f)


def collect_all_listings(config: dict) -> list[Listing]:
    all_listings: list[Listing] = []

    if config.get("kleinanzeigen", {}).get("enabled"):
        urls = config["kleinanzeigen"].get("search_urls", [])
        if urls:
            all_listings.extend(fetch_kleinanzeigen_listings(urls))

    email_cfg = config.get("email_alerts", {})
    if email_cfg.get("enabled"):
        imap_user = os.environ.get("GMAIL_IMAP_USER")
        imap_pass = os.environ.get("GMAIL_IMAP_APP_PASSWORD")
        if imap_user and imap_pass:
            all_listings.extend(fetch_email_alert_listings(
                imap_host=email_cfg.get("imap_host", "imap.gmail.com"),
                imap_port=email_cfg.get("imap_port", 993),
                imap_user=imap_user,
                imap_app_password=imap_pass,
                sender_filters=email_cfg.get("sender_filters", []),
                lookback_hours=email_cfg.get("lookback_hours", 26),
            ))
        else:
            logger.warning("GMAIL_IMAP_USER/GMAIL_IMAP_APP_PASSWORD nicht gesetzt - E-Mail-Alerts übersprungen.")

    return all_listings


def main() -> None:
    config = load_config()
    criteria = config["criteria"]

    all_listings = collect_all_listings(config)
    logger.info("Insgesamt %d Listings aus allen Quellen", len(all_listings))

    matching = [l for l in all_listings if l.matches_criteria(criteria)]
    logger.info("%d Listings erfüllen die Kriterien", len(matching))

    sent_keys = load_cache()
    new_listings = [l for l in matching if l.dedup_key not in sent_keys]
    logger.info("%d davon sind neu (noch nicht gesendet)", len(new_listings))

    if not new_listings:
        logger.info("Keine neuen Treffer - kein Versand.")
        return

    api_key = os.environ.get("DEEPSEEK_API_KEY")
    ai_cfg = config.get("ai_evaluation", {})
    evaluated = []

    for listing in new_listings:
        if ai_cfg.get("enabled") and api_key:
            evaluation = evaluate_listing(
                listing,
                comparable_pool=matching,
                api_key=api_key,
                model=ai_cfg.get("model", "deepseek-chat"),
                max_comparables=ai_cfg.get("comparable_listings_count", 8),
            )
        else:
            evaluation = "(KI-Bewertung deaktiviert oder kein API-Key gesetzt.)"
        evaluated.append((listing, evaluation))

    smtp_user = os.environ.get("GMAIL_SMTP_USER")
    smtp_pass = os.environ.get("GMAIL_SMTP_APP_PASSWORD")
    notify_cfg = config["notification"]

    if smtp_user and smtp_pass:
        send_digest(
            smtp_user=smtp_user,
            smtp_app_password=smtp_pass,
            recipient=notify_cfg["recipient_email"],
            subject=f"{notify_cfg.get('subject_prefix', 'Immo-Digest')} ({len(evaluated)})",
            evaluated_listings=evaluated,
        )
    else:
        logger.error("GMAIL_SMTP_USER/GMAIL_SMTP_APP_PASSWORD nicht gesetzt - kein Versand möglich.")
        return

    sent_keys.update(l.dedup_key for l in new_listings)
    save_cache(sent_keys)
    logger.info("Cache aktualisiert (%d Einträge gesamt).", len(sent_keys))


if __name__ == "__main__":
    main()
