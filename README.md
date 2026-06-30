# Immo-Digest

Automatische Benachrichtigung bei neuen Immobilien-Angeboten, die deinen Kriterien
entsprechen, inkl. KI-Preiseinschätzung im Vergleich zu ähnlichen Angeboten.

## Was das System macht und was nicht

- **Kleinanzeigen.de**: wird per RSS-Suchfeed abgefragt (öffentlich, kein Login nötig).
- **ImmoScout24 / Immowelt**: werden NICHT gescraped (verstößt gegen deren AGB und
  technische Schutzmaßnahmen). Stattdessen liest das Script die E-Mail-Benachrichtigungen
  aus, die du dir selbst über einen Suchauftrag zuschicken lässt - das ist rechtlich
  unproblematisch, weil es deine eigene Mailbox ist.

## Setup

### 1. Repo vorbereiten
Lege die Dateien in einem neuen (privaten) GitHub-Repo ab, analog zu deinem
News-Digest-Repo.

### 2. Suchaufträge bei ImmoScout24/Immowelt anlegen
- Auf immobilienscout24.de und/oder immowelt.de einen Suchauftrag mit genau deinen
  Kriterien (Ort, Preis, Zimmer, Größe, Kauf/Miete) erstellen.
- E-Mail-Benachrichtigung aktivieren (möglichst "sofort" statt "täglich", damit der
  Digest aktuell bleibt).

### 3. Kleinanzeigen-Such-URL holen
- Auf kleinanzeigen.de eine Suche mit deinen Filtern durchführen.
- In der Adresszeile `/s-` durch `/s-rss/` ersetzen, z.B.:
  `https://www.kleinanzeigen.de/s-wohnung-mieten/berlin/c203`
  → `https://www.kleinanzeigen.de/s-rss/wohnung-mieten/berlin/c203`
- Diese URL(s) im Browser testen (sollte XML zurückgeben) und in `config.json` unter
  `kleinanzeigen.search_urls` eintragen. Mehrere URLs möglich (z.B. eine für Kauf, eine
  für Miete, oder pro Stadtteil).

### 4. config.json anpassen
- `criteria`: Preis-, Größen-, Zimmer-Grenzen, deal_types, property_types
- `notification.recipient_email` / `sender_email`: deine Adressen

### 5. Gmail App-Passwörter erstellen
Unter https://myaccount.google.com/apppasswords:
- Eines zum **Senden** (kannst du wiederverwenden, falls schon für den News-Digest
  vorhanden)
- Eines zum **Lesen** der Alert-Mails (IMAP) - kann dasselbe sein, wenn es volle
  Mail-Rechte hat

### 6. GitHub Secrets setzen
Im Repo unter Settings → Secrets and variables → Actions:
- `DEEPSEEK_API_KEY`
- `GMAIL_SMTP_USER`, `GMAIL_SMTP_APP_PASSWORD`
- `GMAIL_IMAP_USER`, `GMAIL_IMAP_APP_PASSWORD`

### 7. Repo-Schreibrechte für Actions
Wie bei deinem News-Digest: Settings → Actions → General → Workflow permissions →
"Read and write permissions".

### 8. Testen
- Workflow manuell über "Run workflow" (workflow_dispatch) starten.
- Im Actions-Log prüfen: wie viele Listings pro Quelle gefunden, wie viele nach Filter,
  wie viele neu.
- Falls Kleinanzeigen 0 Treffer liefert: RSS-URL direkt im Browser aufrufen und prüfen.
- Falls E-Mail-Alerts 0 Treffer liefern: `sender_filters` in `config.json` mit der
  tatsächlichen Absenderadresse abgleichen (Mail-Header prüfen).

## Bekannte Einschränkungen

- Die HTML-Struktur der ImmoScout24/Immowelt-Alert-Mails kann sich ändern, dann muss
  der Parser in `sources/email_alerts.py` angepasst werden (gleiches Prinzip wie bei
  deinem News-Digest, wenn ein Feed mal anders aussieht als erwartet).
- Preisvergleich basiert nur auf Listings aus demselben Lauf (kein historisches
  Preisdatenbank-Tracking). Über die Zeit ließe sich das ausbauen, indem alle
  gesehenen Preise mit Zeitstempel in einer zusätzlichen JSON gespeichert werden.
- Ich konnte die RSS-/E-Mail-Parser in dieser Umgebung nicht live gegen die echten
  Portale testen (kein Internetzugriff im Sandbox). Erstes Testen via
  `workflow_dispatch` und Logs ist also nötig, bevor der Cron-Schedule sich darauf
  verlässt.
