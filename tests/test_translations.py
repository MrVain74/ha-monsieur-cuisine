"""Übersetzungen: gleiche Schlüssel und Platzhalter wie strings.json.

Fehlt in einer Sprache ein Schlüssel, zeigt Home Assistant den englischen Text –
das ist erlaubt. Ein **überzähliger** Schlüssel (Tippfehler) oder ein anderer
Platzhalter bricht dagegen die Anzeige.
"""
import json
import re
from pathlib import Path

import pytest

COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "monsieur_cuisine"
SPRACHEN = sorted(p.stem for p in (COMPONENT / "translations").glob("*.json"))

# Regel von hassfest für Schlüssel (Zustände eingeschlossen).
SCHLUESSEL = re.compile(r"^(?!.+[_-]{2})(?![_-])[a-z0-9-_]+(?<![_-])$")


def _flach(daten: dict, pfad: str = "") -> dict[str, str]:
    out: dict[str, str] = {}
    for k, v in daten.items():
        if isinstance(v, dict):
            out.update(_flach(v, f"{pfad}{k}."))
        else:
            out[f"{pfad}{k}"] = v
    return out


def _lesen(name: str) -> dict[str, str]:
    return _flach(json.loads((COMPONENT / name).read_text(encoding="utf-8")))


BASIS = _lesen("strings.json")


def test_en_ist_gleich_strings():
    assert _lesen("translations/en.json") == BASIS


@pytest.mark.parametrize("sprache", SPRACHEN)
def test_keine_fremden_schluessel_und_gleiche_platzhalter(sprache):
    texte = _lesen(f"translations/{sprache}.json")
    assert set(texte) <= set(BASIS)
    for schluessel, text in texte.items():
        assert text.strip(), schluessel
        assert re.findall(r"{\w+}", text) == re.findall(r"{\w+}", BASIS[schluessel]), schluessel


def test_schluessel_halten_die_hassfest_regel():
    for schluessel in BASIS:
        for teil in schluessel.split("."):
            assert SCHLUESSEL.match(teil), schluessel
