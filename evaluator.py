"""
Bewertet ein Listing mit der DeepSeek-API: Einschätzung des Preises im Vergleich
zu Vergleichsobjekten aus der gleichen Region (aus den Kleinanzeigen-Treffern
desselben Laufs, ohne zusätzliche Requests) sowie allgemeine Plausibilitäts-
prüfung (z.B. "Preis pro m² wirkt für die Lage knapp X% unter/über Durchschnitt").

Nutzt denselben DEEPSEEK_API_KEY wie dein bestehendes News-Digest-System.
"""
import logging
import statistics
import requests
from listing import Listing

logger = logging.getLogger(__name__)

DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"


def _build_comparables_summary(target: Listing, pool: list[Listing], max_count: int = 8) -> str:
    """Vergleichsobjekte: gleicher deal_type/property_type, mit Preis und Größe,
    nicht das Objekt selbst."""
    candidates = [
        l for l in pool
        if l.dedup_key != target.dedup_key
        and l.price_per_qm is not None
        and l.deal_type == target.deal_type
        and l.property_type == target.property_type
    ]
    candidates = candidates[:max_count]

    if not candidates:
        return "Keine Vergleichsobjekte aus diesem Lauf verfügbar."

    qm_prices = [c.price_per_qm for c in candidates]
    median_qm_price = statistics.median(qm_prices)

    lines = [f"Median €/m² der {len(candidates)} Vergleichsobjekte: {median_qm_price:.2f} €/m²"]
    for c in candidates:
        lines.append(f"- {c.title[:60]}: {c.price_eur:.0f} €, {c.size_qm:.0f} m², {c.price_per_qm:.2f} €/m²")
    return "\n".join(lines)


def evaluate_listing(target: Listing, comparable_pool: list[Listing], api_key: str,
                      model: str = "deepseek-chat", max_comparables: int = 8) -> str:
    comparables_text = _build_comparables_summary(target, comparable_pool, max_comparables)

    target_summary = (
        f"Titel: {target.title}\n"
        f"Typ: {target.deal_type or 'unbekannt'} / {target.property_type or 'unbekannt'}\n"
        f"Preis: {target.price_eur} €\n"
        f"Größe: {target.size_qm} m²\n"
        f"Zimmer: {target.rooms}\n"
        f"Preis/m²: {target.price_per_qm}\n"
        f"Ort: {target.location or 'unbekannt'}\n"
        f"Beschreibung (Auszug): {target.description[:600]}"
    )

    prompt = f"""Du bewertest ein Immobilienangebot für einen privaten Interessenten in Deutschland.

ANGEBOT:
{target_summary}

VERGLEICHSOBJEKTE AUS DERSELBEN SUCHE:
{comparables_text}

Gib eine knappe Einschätzung (max. 5 Sätze, Deutsch, ohne Floskeln) zu:
1. Wirkt der Preis im Vergleich zu den Vergleichsobjekten günstig, marktüblich oder teuer?
2. Auffälligkeiten in der Beschreibung (z.B. Sanierungsbedarf, Provision, fehlende Angaben)?
3. Eine klare Handlungsempfehlung (z.B. "anschauen", "Preis hinterfragen", "eher meiden").

Antworte nur mit der Einschätzung, keine Einleitung."""

    try:
        resp = requests.post(
            DEEPSEEK_URL,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 300,
                "temperature": 0.3,
            },
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"].strip()
    except Exception as exc:
        logger.warning("KI-Bewertung fehlgeschlagen für %s: %s", target.url, exc)
        return "(KI-Bewertung nicht verfügbar - bitte manuell prüfen.)"
