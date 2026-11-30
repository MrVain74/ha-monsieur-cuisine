"""Schritt-Übersetzer: macht aus Rezepttext Maschinenschritte.

Küchenmaschinen-Rezepte schreiben Einstellungen fast immer gleich:
    "30 Sek./Stufe 5", "10 Min./100 °C/Stufe 1", "5 Min./Varoma/Linkslauf/Stufe 1"
Der Übersetzer erkennt solche Ketten, zerlegt Schritte in Text- und
Maschinenschritte und baut Zutatenzeilen in das Monsieur-Cuisine-Format um.

Ergebnis ist immer ein Vorschlag: unsichere Stellen landen in recipe.warnings.
"""
from __future__ import annotations

import re

from .models import (
    MAX_DESCRIPTION,
    MAX_SPEED,
    MAX_TEMPERATURE,
    MAX_TITLE,
    Ingredient,
    MachineSetting,
    Step,
)

# --- Einstellungs-Ketten ---------------------------------------------------

_TIME_UNIT = r"(?:minutes?|mins?|minuten?|seconds?|secs?|sekunden?|sek|hours?|hrs?|std|s)\b\.?"
_DURATION = rf"\d+(?:[.,]\d+)?\s*{_TIME_UNIT}"
_TIME = rf"{_DURATION}(?:\s+(?:and\s+)?{_DURATION})*"
_TEMP = r"\d{2,3}\s*°\s*(?:C\b|(?![a-z]))|Varoma"
_DIR = r"Linkslauf|↺|Rechtslauf|reverse(?:\s+rotation)?|clockwise"
_SPEED = r"(?:Sanft)?[Rr]ührstufe|(?:Stufe|speed)\s*\d{1,2}(?:[.,]5)?(?!\d|[.,]\d)|Turbo"
_TOKEN = rf"(?:{_TIME}|{_TEMP}|{_DIR}|{_SPEED})"
_SEPARATOR = r"(?:\s*/\s*|\s*,\s*(?:(?:at|on|for|in)\s+)?|\s+(?:at|on|for|in)\s+)"
_CHAIN = re.compile(rf"(?<!\w){_TOKEN}(?:{_SEPARATOR}{_TOKEN})*(?!\w)", re.IGNORECASE)

_SCALE = re.compile(r"(\d+)\s*g\b[^.]*?\b(einwiegen|abwiegen|einwägen|abwägen)", re.IGNORECASE)
_EN_SCALE = re.compile(r"\bweigh(?:\s+out)?\s+(\d+)\s*(?:g|grams?)\b", re.IGNORECASE)


def parse_setting(chain: str, warnings: list[str] | None = None, *, language: str = "de-DE") -> MachineSetting | None:
    """Wandelt eine Kette wie "10 Min./100 °C/Stufe 1" in eine Einstellung um."""
    warnings = warnings if warnings is not None else []
    english = language.startswith("en")
    if not _CHAIN.fullmatch(chain.strip()):
        return None
    tokens = re.findall(_TOKEN, chain.strip(), flags=re.IGNORECASE)
    s = MachineSetting()
    has_speed = False
    for t in tokens:
        low = t.lower()
        if re.fullmatch(_TIME, t, re.IGNORECASE):
            s.time_s += _seconds(t)
        elif low == "varoma":
            s.temperature = 120
            warnings.append(f"{chain}: Varoma mapped to 120 °C. Use the steam program for steaming." if english
                            else f"„{chain}“: Varoma als 120 °C übernommen. Zum Dampfgaren das Programm „Dampfgaren“ wählen.")
        elif re.fullmatch(_TEMP, t, re.IGNORECASE):
            temp = int(re.match(r"\d+", t).group())
            if temp > MAX_TEMPERATURE:
                warnings.append(f"{chain}: temperature limited to {MAX_TEMPERATURE} °C." if english
                                else f"„{chain}“: {temp} °C über Gerätemaximum, auf {MAX_TEMPERATURE} °C begrenzt.")
                temp = MAX_TEMPERATURE
            s.temperature = temp
        elif low in ("linkslauf", "↺", "reverse", "reverse rotation"):
            s.clockwise = False
        elif low in ("rechtslauf", "clockwise"):
            s.clockwise = True
        elif low == "turbo":
            warnings.append(f"{chain}: turbo is unsupported. Keep this step as text." if english
                            else f"„{chain}“: Turbo wird noch nicht unterstützt. Der Schritt bleibt als Text.")
            return None
        elif "rührstufe" in low:
            s.speed = 1
            has_speed = True
            warnings.append(f"{chain}: stir speed mapped to speed 1." if english
                            else f"„{chain}“: Rührstufe als Stufe 1 übernommen.")
        elif low.startswith(("stufe", "speed")):
            raw = re.search(r"\d{1,2}(?:[.,]5)?", t).group().replace(",", ".")
            val = float(raw)
            if val != int(val):
                warnings.append(f"{chain}: speed {raw} rounded up to {int(val) + 1}." if english
                                else f"„{chain}“: Stufe {raw} auf {int(val) + 1} aufgerundet.")
                val = int(val) + 1
            s.speed = min(int(val), MAX_SPEED)
            has_speed = True
    if not has_speed:
        return None
    return s


def _seconds(t: str) -> int:
    total = 0
    for num, unit in re.findall(rf"(\d+(?:[.,]\d+)?)\s*({_TIME_UNIT})", t, re.IGNORECASE):
        n = float(num.replace(",", "."))
        unit = unit.lower()
        factor = 3600 if unit.startswith(("h", "std")) else 60 if unit.startswith("min") else 1
        total += int(n * factor)
    return total


# --- Sätze und Titel -------------------------------------------------------

_ABBR = ["Sek.", "Min.", "Std.", "ca.", "z. B.", "evtl.", "ggf.", "bzw.", "Msp.", "Pck.", "Stk.", "EL.", "TL.", "sec.", "min.", "hr."]


def _sentences(text: str) -> list[str]:
    protected = text
    for i, a in enumerate(_ABBR):
        protected = protected.replace(a, f"§{i}§")
    parts = re.split(r"(?<=[.!?])\s+", protected.strip())
    out = []
    for p in parts:
        for i, a in enumerate(_ABBR):
            p = p.replace(f"§{i}§", a)
        if p.strip():
            out.append(p.strip())
    return out


def _clean(text: str) -> str:
    text = re.sub(r"\s{2,}", " ", text)
    text = re.sub(r"\s+([.,;:])", r"\1", text)
    text = re.sub(r"\(\s*\)", "", text)
    return text.strip(" ,;")


_TITLE_MAX_SOFT = 50


def _cap(t: str) -> str:
    return t[:1].upper() + t[1:]


def _shorten(t: str, limit: int = _TITLE_MAX_SOFT) -> str:
    if len(t) <= limit:
        return t
    return t[: limit - 1].rsplit(" ", 1)[0].rstrip(",;") + "…"


def make_title(text: str) -> str:
    """Kurzer Titel: erster Satz, bis zum ersten Komma, höchstens ~50 Zeichen."""
    first = _sentences(_clean(text))[0] if text.strip() else ""
    first = re.sub(r"^[A-ZÄÖÜa-zäöü]+:\s*", "", first).rstrip(".!")  # "Boden: …" → "…"
    head = re.split(r"[,;:–]", first, maxsplit=1)[0].strip()
    return _cap(_shorten(head if len(head) >= 6 else first))[:MAX_TITLE]


def machine_title(text: str, language: str = "de-DE") -> str:
    """Titel für Maschinenschritte: die Tätigkeit am Satzende.

    "… Messbecher einsetzen und verkneten." → "Verkneten"
    "… geben und fein pulverisieren – so löst …" → "Fein pulverisieren"
    """
    if language.startswith("en"):
        text = re.sub(r"\b(?:for|at|on|in)\s*[.!]?$", "", text, flags=re.I).strip(" ,.!;")
        return make_title(text) if text else "Mix"
    core = re.split(r"\s[–-]\s|;", _clean(text).rstrip(".!"), maxsplit=1)[0]
    tail = re.split(r"\bund\b|,", core)[-1].strip()
    if 3 <= len(tail) <= 40:
        return _cap(tail)
    return make_title(text) if text.strip() else "Mixen"


# Sätze, die nur ergänzen und beim vorherigen Maschinenschritt bleiben sollen
_HINT = re.compile(r"^(Nicht|Achtung|Tipp|Hinweis|Dabei|Sonst|So\b|Wichtig)", re.IGNORECASE)


def _chunks(text: str, limit: int = MAX_DESCRIPTION) -> list[str]:
    """Teilt zu lange Beschreibungen an Satzgrenzen."""
    if len(text) <= limit:
        return [text]
    out, cur = [], ""
    for s in _sentences(text):
        if cur and len(cur) + 1 + len(s) > limit:
            out.append(cur)
            cur = s
        else:
            cur = f"{cur} {s}".strip()
    if cur:
        out.append(cur)
    return [c[:limit] for c in out]


# --- Schritte --------------------------------------------------------------

def translate_step(text: str, warnings: list[str], *, language: str = "de-DE") -> list[Step]:
    """Zerlegt einen Rezeptschritt in Text- und Maschinenschritte."""
    steps: list[Step] = []
    pending: list[str] = []

    def flush() -> None:
        if not pending:
            return
        body = " ".join(pending)
        for i, chunk in enumerate(_chunks(body)):
            suffix = " (continued)" if language.startswith("en") else " (Forts.)"
            title = make_title(chunk) + (suffix if i else "")
            steps.append(Step(title=title[:MAX_TITLE], description=chunk))
        pending.clear()

    for sentence in _sentences(text):
        # An incomplete English setting can lose a temperature, time or direction.
        # Keep the original instruction if we cannot represent it faithfully.
        if re.search(r"\b(?:speed|weigh)\b", sentence, re.I) and re.search(
            r"°\s*F\b|\bfahrenheit\b|\b(?:not|never|don't)\b|\bspeed\s*\d+\s*[-\u2013]\s*\d", sentence, re.I
        ):
            pending.append(sentence)
            continue
        chains = [m for m in _CHAIN.finditer(sentence) if re.search(_SPEED, m.group(), re.IGNORECASE)]
        if chains and re.search(r"\bspeed\s*\d", sentence, re.I):
            remaining = sentence
            for match in chains:
                remaining = remaining.replace(match.group(), "", 1)
            if re.search(rf"{_TIME}|{_TEMP}|\breverse\b|\bspeed\b", remaining, re.I):
                pending.append(sentence)
                continue
        settings = []
        for m in chains:
            st = parse_setting(m.group(), warnings, language=language)
            if st:
                settings.append((m, st))
        if not settings:
            last = steps[-1] if steps and not pending else None
            if last and last.setting and _HINT.match(sentence) \
                    and len(last.description) + 1 + len(sentence) <= MAX_DESCRIPTION:
                # Hinweis gehört zum vorherigen Maschinenschritt
                last.description = f"{last.description} {sentence}".strip()
                continue
            scale = _SCALE.search(sentence) or _EN_SCALE.search(sentence)
            if scale:
                flush()
                desc = _clean(sentence)
                steps.append(Step(title=make_title(desc), description=desc[:MAX_DESCRIPTION],
                                  setting=MachineSetting(mode="scale", weight=int(scale.group(1)))))
            else:
                pending.append(sentence)
            continue
        flush()
        rest = sentence
        for m, _ in settings:
            rest = rest.replace(m.group(), "")
        desc = _clean(rest)
        for _, st in settings:
            title = machine_title(desc, language)
            # Retain the source wording for English instructions, including connectors.
            description = _clean(sentence) if language.startswith("en") else desc
            steps.append(Step(title=title, description=description[:MAX_DESCRIPTION], setting=st))
    flush()
    return steps


# --- Zutaten ---------------------------------------------------------------

# Einheiten, die der Website-Editor anbietet
_UNIT_MAP = {
    "g": "g", "gramm": "g",
    "el": "El", "esslöffel": "El",
    "tl": "Tl", "teelöffel": "Tl",
    "prise": "Prise", "prisen": "Prisen",
    "msp": "Msp.", "msp.": "Msp.", "messerspitze": "Msp.",
    "stück": "Stück", "stk": "Stück", "stk.": "Stück", "st.": "Stück",
}

_AMOUNT = r"(?:\d+\s+)?\d+/\d+|\d+(?:[.,]\d+)?(?:\s*-\s*\d+(?:[.,]\d+)?)?"
_LINE = re.compile(rf"^\s*(?P<amount>{_AMOUNT})?\s*(?P<unit>[A-Za-zÄÖÜäöüß.]+)?\s+(?P<name>.+?)\s*$")
_FRACTIONS = str.maketrans({"½": " 1/2", "¼": " 1/4", "¾": " 3/4", "⅓": " 1/3", "⅔": " 2/3", "⅛": " 1/8"})
_EN_UNITS = {"g": "g", "gram": "g", "grams": "g"}
_FREE_UNITS = {
    "kg", "ml", "l", "liter", "päckchen", "pck", "dose", "dosen", "bund", "becher",
    "glas", "zehe", "zehen", "scheibe", "scheiben", "messlöffel", "tasse", "tassen",
    "tbsp", "tsp", "tablespoon", "tablespoons", "teaspoon", "teaspoons", "cup", "cups",
    "pinch", "pinches", "oz", "ounce", "ounces", "lb", "lbs", "pound", "pounds",
    "litre", "litres", "liters", "clove", "cloves", "can", "cans", "bunch", "bunches",
}


def map_ingredient(name: str, amount: float | str | None, unit: str | None, *, language: str = "de-DE") -> Ingredient:
    """Bringt Menge/Einheit in die Form des Monsieur-Cuisine-Editors.

    Unbekannte Einheiten (ml, Päckchen, Dose …) wandern in Klammern an den Namen.
    """
    amt = _fmt_amount(amount)
    u = (unit or "").strip()
    units = _EN_UNITS if language.startswith("en") else _UNIT_MAP
    key = u.lower() if u.lower() in units else u.lower().rstrip(".")
    if not u:
        return Ingredient(name=name.strip(), amount=amt, unit="")
    if key == "kg" and amt:
        return Ingredient(name=name.strip(), amount=_fmt_amount(_to_float(amt) * 1000), unit="g")
    if key in units:
        return Ingredient(name=name.strip(), amount=amt, unit=units[key])
    return Ingredient(name=f"{name.strip()} ({u})", amount=amt, unit="")


def parse_ingredient_line(line: str, *, language: str = "de-DE") -> Ingredient:
    """ "100 g Mandeln, gemahlen" → Ingredient(name, amount, unit)."""
    line = line.strip()
    m = _LINE.match(line.translate(_FRACTIONS))
    if not m or not m.group("amount"):
        return Ingredient(name=line)
    amount, unit, name = m.group("amount"), m.group("unit"), m.group("name")
    if unit and unit.lower().rstrip(".") not in (*_UNIT_MAP, *_EN_UNITS, *_FREE_UNITS):
        # kein Einheitswort, sondern Teil des Namens ("2 Eier")
        name = f"{unit} {name}"
        unit = None
    try:
        return map_ingredient(name, amount, unit, language=language)
    except (ValueError, ZeroDivisionError):
        return Ingredient(name=line)


def _to_float(v: str) -> float:
    return float(str(v).replace(",", ".").split("-")[0].strip())


def _fmt_amount(v) -> str:
    if v is None or v == "":
        return ""
    if isinstance(v, (int, float)):
        f = float(v)
    else:
        s = str(v).strip()
        if "/" in s:
            whole, _, fraction = s.rpartition(" ")
            a, b = fraction.split("/", 1)
            f = float(whole or 0) + float(a) / float(b)
        else:
            f = _to_float(s)  # bei Spannen ("1-2") zählt der erste Wert
    # Der Editor nutzt ein Zahlenfeld → Dezimalpunkt
    return str(int(f)) if f == int(f) else f"{f:.2f}".rstrip("0").rstrip(".")
