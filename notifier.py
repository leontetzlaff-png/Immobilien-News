"""
Versendet den HTML-Digest per Gmail SMTP - gleiches Prinzip wie dein News-Digest.
"""
import smtplib
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from listing import Listing

logger = logging.getLogger(__name__)


def build_html(evaluated_listings: list[tuple[Listing, str]]) -> str:
    if not evaluated_listings:
        return "<p>Keine neuen Treffer in diesem Lauf.</p>"

    rows = []
    for listing, evaluation in evaluated_listings:
        price = f"{listing.price_eur:.0f} €" if listing.price_eur else "Preis unbekannt"
        size = f"{listing.size_qm:.0f} m²" if listing.size_qm else "Größe unbekannt"
        rooms = f"{listing.rooms:g} Zi." if listing.rooms else ""
        qm_price = f"{listing.price_per_qm:.2f} €/m²" if listing.price_per_qm else ""

        rows.append(f"""
        <div style="border:1px solid #ddd;border-radius:8px;padding:16px;margin-bottom:16px;font-family:Arial,sans-serif;">
          <h3 style="margin:0 0 8px 0;"><a href="{listing.url}" style="color:#1a73e8;text-decoration:none;">{listing.title}</a></h3>
          <p style="margin:0 0 8px 0;color:#555;">
            <b>{price}</b> &middot; {size} &middot; {rooms} &middot; {qm_price}
            &middot; Quelle: {listing.source}
          </p>
          <p style="margin:0;background:#f5f5f5;padding:10px;border-radius:6px;font-size:14px;">
            <b>KI-Einschätzung:</b><br>{evaluation}
          </p>
        </div>
        """)

    return f"""
    <html><body style="font-family:Arial,sans-serif;">
      <h2>Neue Immobilien-Treffer ({len(evaluated_listings)})</h2>
      {''.join(rows)}
    </body></html>
    """


def send_digest(
    smtp_user: str,
    smtp_app_password: str,
    recipient: str,
    subject: str,
    evaluated_listings: list[tuple[Listing, str]],
) -> None:
    html = build_html(evaluated_listings)

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = smtp_user
    msg["To"] = recipient
    msg.attach(MIMEText(html, "html", "utf-8"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(smtp_user, smtp_app_password)
        server.sendmail(smtp_user, recipient, msg.as_string())

    logger.info("Digest mit %d Listings versendet an %s", len(evaluated_listings), recipient)
