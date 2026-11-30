"""Aufbereitung von Einkaufsliste und Wochenplaner – ohne HA-Abhängigkeit.

Reine Datenlogik (gut testbar). Die HA-Plattformen ``todo.py``/``calendar.py``
wickeln das Ergebnis nur noch in ``TodoItem`` bzw. ``CalendarEvent``.

Formate (am echten Konto bestätigt, Details in ``claude/api.md``):
  * Einkaufsliste: ``shoppingListRecipes[].recipe.ingredients[]`` (verschachtelt)
    plus ``shoppingListCustomItems[]`` (flach, ohne Einheit/Kategorie).
    ``amount`` ist eine Zeichenkette und kann Unicode-Brüche enthalten (½, ¼) –
    niemals naiv in eine Zahl wandeln.
  * Wochenplaner: ``plannedTime`` = ``"YYYY-MM-DD HH:MM:SS"`` (Uhrzeit stets
    00:00:00) → nur der Tag zählt (Ganztagstermin).
"""
from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, replace
from fractions import Fraction
import re
import unicodedata

from datetime import date, datetime, time, timedelta, tzinfo


@dataclass(frozen=True)
class ShoppingEntry:
    """Ein Eintrag der Einkaufsliste, quellenunabhängig aufbereitet."""

    uid: str | None   # "r:<id>" (Rezept-Zutat) oder "c:<id>" (freier Eintrag)
    summary: str      # Menge + Einheit + Name, Leeres weggelassen
    ticked: bool
    key: str | None = None  # normalised ingredient name, the identity of a purchase
    # Rows behind this line for writing back: ("r", list recipe item id, ingredient row id) or ("c", custom item id).
    refs: tuple = ()


@dataclass(frozen=True)
class PlannerEvent:
    """Ein geplantes Rezept als Tagesfach."""

    uid: str          # "wp:<id>"
    day: date
    title: str
    description: str | None


def join_text(*teile: str | float | int | None) -> str:
    """Teile mit Leerzeichen verbinden; leere/whitespace-Teile fallen weg."""
    return " ".join(t for t in (str(p).strip() for p in teile if p is not None) if t)


def _row_uid(kind: str, source_id: int | str | None) -> str | None:
    return f"{kind}:{source_id}" if source_id is not None and str(source_id).strip() else None


def _is_ticked(value: object) -> bool:
    return value is True or value == 1 or str(value).lower() in {"true", "1"}


def search_key(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", value.casefold())
                   if not unicodedata.combining(c)).strip()


def _amount_label(rows):
    if len(rows) == 1:
        return join_text(rows[0].get("amount"), rows[0].get("unit"))
    totals = {}
    parts = []
    for row in rows:
        raw = join_text(row.get("amount"))
        unit = str(row.get("unit") or "").strip()
        # Insert a space before vulgar fractions so 1½ stays one plus a half.
        expanded = "".join(" " + c if "VULGAR FRACTION" in unicodedata.name(c, "") else c for c in raw)
        numbers = unicodedata.normalize("NFKC", expanded).replace("⁄", "/").replace(",", ".").split()
        try:
            if len(numbers) == 1 and re.fullmatch(r"\d+(?:[.]\d+|/\d+)?", numbers[0]):
                value = Fraction(numbers[0])
            elif len(numbers) == 2 and numbers[0].isdigit() and re.fullmatch(r"\d+/\d+", numbers[1]):
                value = Fraction(numbers[0]) + Fraction(numbers[1])
            else:
                raise ValueError
        except (ValueError, ZeroDivisionError):
            parts.append(join_text(raw, unit))
            continue
        base, factor = {"kg": ("g", 1000), "l": ("ml", 1000)}.get(unit.casefold(), (unit.casefold(), 1))
        totals[base] = totals.get(base, 0) + value * factor
    labels = []
    for unit, value in totals.items():
        whole, remainder = divmod(value.numerator, value.denominator)
        amount = f"{whole} {remainder}/{value.denominator}" if whole and remainder else str(value)
        labels.append(join_text(amount, unit))
    labels.extend(part for part in parts if part)
    if labels and "" in parts:
        labels.append("…")
    return " + ".join(labels)


def shopping_groups(shopping):
    shopping = shopping or {}
    categories = defaultdict(list)
    recipes = []
    rows = []
    owner = {}
    for entry in shopping.get("shoppingListRecipes") or []:
        recipe = entry.get("recipe") or {}
        ingredients = recipe.get("ingredients") or []
        for row in ingredients:
            owner[id(row)] = entry.get("id")
        recipes.append((recipe.get("name") or recipe.get("title") or "", [
            _single(row, "r", entry.get("id")) for row in ingredients]))
        rows.extend(ingredients)
    counts = Counter(_row_uid("r", row.get("id")) for row in rows)
    groups = defaultdict(list)
    for index, row in enumerate(sorted(rows, key=lambda r: (
            (r.get("ingredientCategory") or {}).get("order") or 0, r.get("order") or 0))):
        category = (row.get("ingredientCategory") or {}).get("name") or ""
        uid = _row_uid("r", row.get("id"))
        identifier = row.get("systemIngredientId")
        identity = str(identifier) if str(identifier).isdigit() and int(identifier) > 0 else None
        name = " ".join((row.get("name") or "").casefold().split())
        key = identity or name
        if not uid or counts[uid] > 1 or not key:
            key = ("row", index)
        groups[(category, key, _is_ticked(row.get("isTicked")))].append(row)
    # Same name in the same category means one purchase, even with two ingredient ids.
    merged = defaultdict(list)
    for (category, key, ticked), members in groups.items():
        name = " ".join((members[0].get("name") or "").casefold().split())
        merged[(category, key if isinstance(key, tuple) or not name else name, ticked)].extend(members)
    groups = merged
    for (category, key, ticked), members in groups.items():
        item = _single(members[0], "r", owner.get(id(members[0])))
        if len(members) > 1:
            refs = tuple(ref for row in members for ref in _single(row, "r", owner.get(id(row))).refs)
            item = ShoppingEntry(f"group:{category}:{key}:{int(ticked)}",
                join_text(_amount_label(members), members[0].get("name")), ticked, item.key, refs)
        elif counts[item.uid] > 1:
            item = replace(item, uid=None)
        categories[category].append(item)
    custom = [_single(row, "c") for row in shopping.get("shoppingListCustomItems") or []]
    counts = Counter(item.uid for item in custom)
    custom = [replace(item, uid=None) if counts[item.uid] > 1 else item for item in custom]
    if custom:
        categories[""].extend(custom)
        recipes.append(("", custom))
    return list(categories.items()), recipes


def _single(row, kind, owner=None):
    row_id = row.get("id")
    if kind == "c":
        refs = (("c", row_id),) if row_id is not None else ()
    else:
        refs = (("r", owner, row_id),) if owner is not None and row_id is not None else ()
    return ShoppingEntry(_row_uid(kind, row_id),
                         join_text(row.get("amount"), row.get("unit"), row.get("name") or "?"),
                         _is_ticked(row.get("isTicked")),
                         " ".join((row.get("name") or "").casefold().split()) or None, refs)


# Supermarket aisle of a shopping line. Staples and packaged goods win over the
# manufacturer's category (tinned tomatoes are not fresh vegetables); then the
# category, then words in the line. The panel and the list copy share this.
AISLE_ORDER = ("produce", "meat", "dairy", "bakery", "pantry", "other", "staples")
_AISLE_WORDS = [(key, re.compile(pattern, re.IGNORECASE)) for key, pattern in (
    ("staples", r"\b(salt|salz|pepper,? (black|white|ground)|(black|white|ground) pepper|pfeffer|sugar|zucker"
                r"|(olive|vegetable|sunflower|rapeseed|cooking) oil|öl\b|vinegar|essig|water|wasser|dried|getrocknet"
                r"|oregano|thyme|thymian|marjoram|majoran|cumin|kreuzkümmel|nutmeg|muskat|cinnamon|zimt|bay lea|lorbeer"
                r"|paprika powder|paprika, (sweet|hot|smoked)|paprikapulver|edelsüß|curry powder|currypulver|chilli flakes|spice|gewürz)"),
    ("pantry", r"\b(stock|broth|brühe|tin\b|jar\b|dose\b|canned|coconut milk|kokosmilch|paste|purée|puree|passata|sauce|soße)"),
    ("meat", r"\b(beef|pork|chicken|poultry|turkey|lamb|bacon|ham|mince|sausage|frankfurter|wiener|goulash|fish|salmon|cod"
             r"|tuna|prawn|shrimp|rind|schwein|hähnchen|huhn|pute|speck|schinken|hack|wurst|würstchen|gulasch|fisch|lachs)"),
    ("dairy", r"\b(milk|butter|cream|crème|creme|cheese|gouda|parmesan|mozzarella|feta|yogh?urt|quark|egg|milch|sahne|käse|joghurt|ei\b|eier)"),
    ("bakery", r"\b(bread|roll|toast|baguette|brot|brötchen)"),
    ("pantry", r"\b(flour|mehl|yeast|hefe|pasta|noodle|nudel|rice|reis|honey|honig|mustard|senf|lentil|linse|beans|bohnen|nuts|nüsse|grains)"),
    ("produce", r"\b(onion|zwiebel|garlic|knoblauch|potato|kartoffel|tomato|tomate|carrot|karotte|möhre|pepper|paprika|leek|lauch"
                r"|celery|sellerie|parsley|petersilie|coriander|koriander|basil|basilikum|lemon|zitrone|lime|limette|mango|pumpkin"
                r"|kürbis|squash|courgette|zucchini|spinach|spinat|cabbage|kohl|ginger|ingwer|chilli|apple|apfel|banana|banane"
                r"|berr|beere|mushroom|pilz|lettuce|salat|cucumber|gurke|herb|kräuter|fresh)"),
)]
_AISLE_CATEGORIES = [(key, re.compile(pattern, re.IGNORECASE)) for key, pattern in (
    ("produce", r"potato|vegetable|fruit|herb|kartoffel|gemüse|obst|kräuter"),
    ("meat", r"beef|pork|poultry|meat|fish|rind|schwein|geflügel|fleisch|fisch"),
    ("dairy", r"milk|dairy|egg|cheese|milch|käse|\beier?\b"), ("bakery", r"bread|bak|brot"),
    ("pantry", r"pasta|rice|grain|can|tin|baking|nudel|reis|getreide|vorrat|konserv"), ("staples", r"spice|gewürz"),
)]


def aisle(category: str | None, text: str) -> str:
    for key, pattern in _AISLE_WORDS[:2]:
        if pattern.search(text):
            return key
    for key, pattern in _AISLE_CATEGORIES:
        if category and pattern.search(category):
            return key
    for key, pattern in _AISLE_WORDS:
        if pattern.search(text):
            return key
    return "other"


def shopping_entries(shopping: dict | None) -> list[ShoppingEntry]:
    categories, _ = shopping_groups(shopping)
    return [item for _, items in categories for item in items]


def plan_date(wert: str | None) -> date | None:
    """``"2026-10-15 00:00:00"`` → ``date(2026, 10, 15)`` (nur der Tag zählt)."""
    if not wert or len(wert) < 10:
        return None
    try:
        return date.fromisoformat(wert[:10])
    except ValueError:
        return None


def planner_event(eintrag: dict, language: str = "de-DE") -> PlannerEvent | None:
    """Einen Planer-Eintrag aufbereiten; ``None`` wenn kein gültiges Datum."""
    tag = plan_date(eintrag.get("plannedTime"))
    if tag is None:
        return None
    rezept = eintrag.get("recipe") or {}
    english = language.startswith("en")
    duration_label = "Duration" if english else "Dauer"
    url = rezept.get("url")
    if isinstance(url, str) and url.rstrip("/").endswith("/recipe/null"):
        url = None
    teile = [t for t in (
        url,
        f"{duration_label}: {rezept['duration']} min" if rezept.get("duration") else None,
    ) if t]
    return PlannerEvent(
        uid=f"wp:{eintrag.get('id')}",
        day=tag,
        title=rezept.get("name") or ("Recipe" if english else "Rezept"),
        description="\n".join(teile) or None,
    )


def planner_events(weekly_planner: list[dict] | None, language: str = "de-DE") -> list[PlannerEvent]:
    """Mehrere Planer-Einträge aufbereiten (ungültige überspringen)."""
    out: list[PlannerEvent] = []
    for eintrag in weekly_planner or []:
        if (ev := planner_event(eintrag, language)) is not None:
            out.append(ev)
    return out


def planner_windows(first_day: date, end_day: date, zone: tzinfo) -> Iterator[tuple[int, int]]:
    """Local midnight boundaries for [first_day, end_day), at most 30 elapsed days."""
    start = datetime.combine(first_day, time.min, zone)
    while start.date() < end_day:
        next_day = min(start.date() + timedelta(days=30), end_day)
        end = datetime.combine(next_day, time.min, zone)
        if end.timestamp() - start.timestamp() > 30 * 86400:
            # A fall-back transition adds an hour to a 30-day local window.
            end -= timedelta(days=1)
        yield int(start.timestamp()), int(end.timestamp())
        start = end
