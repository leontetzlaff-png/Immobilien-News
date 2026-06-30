"""
Gemeinsames Datenmodell für Immobilien-Listings, egal aus welcher Quelle
(Kleinanzeigen RSS oder ImmoScout24/Immowelt E-Mail-Alert).
"""
from dataclasses import dataclass, asdict, field
from typing import Optional
import hashlib


@dataclass
class Listing:
    source: str                 # "kleinanzeigen" | "immoscout24" | "immowelt"
    listing_id: str             # eindeutige ID (aus URL extrahiert)
    title: str
    url: str
    deal_type: Optional[str] = None     # "miete" | "kauf"
    property_type: Optional[str] = None # "wohnung" | "haus"
    price_eur: Optional[float] = None
    size_qm: Optional[float] = None
    rooms: Optional[float] = None
    location: Optional[str] = None      # Stadt / PLZ / Stadtteil, so genau wie verfügbar
    description: str = ""
    published: Optional[str] = None     # ISO-String, falls vorhanden

    @property
    def price_per_qm(self) -> Optional[float]:
        if self.price_eur and self.size_qm and self.size_qm > 0:
            return round(self.price_eur / self.size_qm, 2)
        return None

    @property
    def dedup_key(self) -> str:
        """Stabiler Schlüssel für den sent_items.json Cache."""
        raw = f"{self.source}:{self.listing_id or self.url}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]

    def matches_criteria(self, criteria: dict) -> bool:
        if criteria.get("deal_types") and self.deal_type:
            if self.deal_type not in criteria["deal_types"]:
                return False
        if criteria.get("property_types") and self.property_type:
            if self.property_type not in criteria["property_types"]:
                return False
        if self.price_eur is not None:
            if self.price_eur < criteria.get("price_min", 0):
                return False
            if self.price_eur > criteria.get("price_max", float("inf")):
                return False
        if self.size_qm is not None:
            if self.size_qm < criteria.get("size_min_qm", 0):
                return False
            if self.size_qm > criteria.get("size_max_qm", float("inf")):
                return False
        if self.rooms is not None:
            if self.rooms < criteria.get("rooms_min", 0):
                return False
            if self.rooms > criteria.get("rooms_max", float("inf")):
                return False
        return True

    def to_dict(self) -> dict:
        return asdict(self)
