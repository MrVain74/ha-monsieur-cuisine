"""Sprache der Konto-Daten – ohne HA-Abhängigkeit.

Die Cloud ordnet Einkaufsliste und Wochenplaner der Sprache zu, in der die App
läuft: Mit ``accept-language: de-DE`` liefert ein polnisches Konto eine leere
Liste, mit ``pl-PL`` die richtige – ohne jede Fehlermeldung. Unbekannte
Kennungen lehnt der Dienst mit HTTP 422 „Invalid language" ab.
"""
from __future__ import annotations

DEFAULT_LANGUAGE = "de-DE"

# Sprache → Kennung der Cloud. Jede am 24.12.2026 mit einem lesenden Abruf
# geprüft (en-GB kennt der Dienst z. B. nicht).
ACCOUNT_LANGUAGES = {
    "bg": "bg-BG", "cs": "cs-CZ", "da": "da-DK", "de": "de-DE", "el": "el-GR",
    "en": "en-US", "es": "es-ES", "fi": "fi-FI", "fr": "fr-FR", "hr": "hr-HR",
    "hu": "hu-HU", "it": "it-IT", "lt": "lt-LT", "nl": "nl-NL", "pl": "pl-PL",
    "pt": "pt-PT", "ro": "ro-RO", "sk": "sk-SK", "sl": "sl-SI", "sv": "sv-SE",
}


def language_candidates(ha_language: str | None) -> list[str]:
    """Kennungen in der Reihenfolge, in der die Automatik sie versucht.

    Zuerst die Sprache von Home Assistant, dann Deutsch (bisher fest
    eingestellt), dann Englisch – ohne Doppelte.
    """
    kurz = (ha_language or "").replace("_", "-").split("-")[0].lower()
    kandidaten = [ACCOUNT_LANGUAGES.get(kurz), DEFAULT_LANGUAGE, ACCOUNT_LANGUAGES["en"]]
    return list(dict.fromkeys(k for k in kandidaten if k))
