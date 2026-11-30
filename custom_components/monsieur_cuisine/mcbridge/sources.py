"""Rezeptquellen → Recipe.

schema.org/Recipe ist das Format, das fast alle Rezeptseiten und auch
Mealie (Export/JSON-LD) liefern. Weitere Quellen bauen auf from_simple() auf.
"""
from __future__ import annotations

import re
from typing import Any, Iterable

from .models import (CATEGORIES_DE, CATEGORIES_EN, COMPLEXITY_EN, MAX_RECIPE_DESCRIPTION, MAX_TITLE,
                     Ingredient, IngredientGroup, Recipe)
from .translator import map_ingredient, parse_ingredient_line, translate_step


def _iso_minutes(v: str | None) -> int:
    """ISO-8601-Dauer (PT1H30M) → Minuten."""
    if not v:
        return 0
    m = re.match(r"P(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?", v)
    if not m:
        return 0
    return int(m.group(1) or 0) * 60 + int(m.group(2) or 0)


def _servings(v: Any, language: str) -> tuple[int, str]:
    default_unit = "servings" if language.startswith("en") else "Portionen"
    if isinstance(v, list):
        v = v[0] if v else ""
    m = re.match(r"\s*(?:serves?\s+)?(\d+)\s*(.*)", str(v or ""), re.I)
    if not m:
        return 4, default_unit
    unit = m.group(2).strip() or default_unit
    return int(m.group(1)), unit


def _instructions(v: Any) -> Iterable[tuple[str, str]]:
    """Yield each instruction as (the source's own step name or "", text)."""
    if isinstance(v, str):
        for line in re.split(r"\n+", v):
            if line.strip():
                yield "", line.strip()
    elif isinstance(v, list):
        for item in v:
            yield from _instructions(item)
    elif isinstance(v, dict):
        if v.get("@type") == "HowToSection":
            yield from _instructions(v.get("itemListElement"))
        else:
            t = v.get("text") or v.get("name")
            if t:
                name = v.get("name") if v.get("text") else ""
                name = " ".join(name.split()) if isinstance(name, str) else ""
                yield ("" if name == " ".join(str(t).split()) else name), str(t)


def from_schema_org(data: dict[str, Any], *, language: str = "de-DE") -> Recipe:
    """Baut ein Recipe aus einem schema.org/Recipe-Objekt (JSON-LD)."""
    english = language.startswith("en")
    servings, unit = _servings(data.get("recipeYield"), language)
    total, cooking = _iso_minutes(data.get("totalTime")), _iso_minutes(data.get("cookTime"))
    r = Recipe(
        language=language,
        title=str(data.get("name") or ("Recipe" if english else "Rezept"))[:80],
        description=str(data.get("description") or "")[:MAX_RECIPE_DESCRIPTION],
        servings=servings,
        serving_unit=unit,
        preparation_min=_iso_minutes(data.get("prepTime")) or max(total - cooking, 0) * bool(cooking),
        ready_in_min=total or cooking,
    )
    # schema.org has no difficulty. The manufacturer requires one. Medium is the import default.
    if english:
        r.complexity_id = COMPLEXITY_EN["medium"]
    r.warnings.append("Difficulty is not part of the recipe data. Medium is used." if english else
                      "Die Schwierigkeit steht nicht in den Rezeptdaten. Es wird Mittel verwendet.")
    categories = CATEGORIES_EN if english else CATEGORIES_DE
    named = data.get("recipeCategory") or []
    for name in [named] if isinstance(named, str) else named:
        key = " ".join(str(name).casefold().replace(" and ", " & ").replace(" und ", " & ").split())
        if key in categories and categories[key] not in r.category_ids:
            r.category_ids.append(categories[key])
        elif key not in categories:
            r.warnings.append((f"Category not available in the manufacturer editor: {name}" if english else
                               f"Kategorie im Hersteller-Editor nicht vorhanden: {name}"))
    if not r.category_ids:
        r.warnings.append("No category. Add recipeCategory, for example Soups & stews." if english else
                          "Keine Kategorie. Bitte recipeCategory ergänzen, zum Beispiel Suppen & Eintöpfe.")
    if r.preparation_min < 1:
        r.warnings.append("Preparation time missing. Saving privately needs at least 1 minute. Add prepTime to the recipe data."
                          if english else
                          "Vorbereitungszeit fehlt. Privates Speichern verlangt mindestens 1 Minute. Bitte prepTime in den Rezeptdaten ergänzen.")
    r.groups.append(IngredientGroup(
        name="Ingredients" if english else "Zutaten",
        ingredients=[parse_ingredient_line(str(x), language=language) for x in data.get("recipeIngredient") or []],
    ))
    named = list(_instructions(data.get("recipeInstructions")))
    instructions = [text for _, text in named]
    names = [item.name for item in r.groups[0].ingredients if item.name.strip()]
    if not names or not instructions:
        r.warnings.append("Ingredients or instructions are missing." if english else "Zutaten oder Anleitungen fehlen.")
    if not data.get("recipeYield"):
        r.warnings.append("Serving count missing. Check the suggested yield." if english else "Portionszahl fehlt. Bitte den Vorschlag prüfen.")
    # Compare words as a review aid. Synonyms and collective instructions require human judgement.
    ignored = {"with","from","the","and","for","mit","und","aus","der","die","das","von","zum","zur"}
    def words(value):
        return {w for w in re.findall(r"[^\W\d_]+", value.casefold()) if len(w) >= 3 and w not in ignored}
    ingredient_words = words(" ".join(names))
    step_words = words(" ".join(instructions))
    title_only = [w for w in sorted(words(r.title) - ingredient_words - step_words)]
    if title_only:
        r.warnings.append(("Check title words absent from ingredients and instructions: " if english else
                           "Titelwörter ohne Entsprechung in Zutaten oder Anleitung prüfen: ") + ", ".join(title_only))
    for name in names:
        if words(name) and not words(name) & step_words:
            r.warnings.append(("Check where this ingredient is used: " if english else
                               "Verwendung dieser Zutat prüfen: ") + name)
    for name, text in named:
        steps = translate_step(text, r.warnings, language=language)
        if name and steps:
            # The source named the whole instruction. When it was split, the name
            # describes its only machine setting, otherwise its first part.
            machine = [step for step in steps if step.setting]
            (machine[0] if len(machine) == 1 else steps[0]).title = name[:MAX_TITLE]
        r.steps.extend(steps)
    _nutrition(r, data.get("nutrition") or {})
    return r


def find_schema_recipe(html: str) -> dict[str, Any] | None:
    """Sucht das schema.org/Recipe-Objekt (JSON-LD) in einer Rezeptseite."""
    import json

    for block in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', html, re.S | re.I):
        try:
            data = json.loads(block.strip())
        except (ValueError, RecursionError):
            continue
        stack = [data]
        while stack:
            item = stack.pop()
            if isinstance(item, list):
                stack.extend(item)
            elif isinstance(item, dict):
                t = item.get("@type")
                if t == "Recipe" or (isinstance(t, list) and "Recipe" in t):
                    return item
                stack.extend(v for k, v in item.items() if k == "@graph")
    return None


def from_html(html: str, *, language: str = "de-DE") -> Recipe:
    data = find_schema_recipe(html)
    if data is None:
        raise ValueError("No schema.org recipe found on this page" if language.startswith("en")
                         else "Kein schema.org-Rezept auf der Seite gefunden")
    return from_schema_org(data, language=language)


def _nutrition(r: Recipe, n: dict[str, Any]) -> None:
    keys = {"calories": "calories", "proteinContent": "protein",
            "carbohydrateContent": "carbohydrate", "fatContent": "fat"}
    for src, dst in keys.items():
        m = re.search(r"\d+(?:[.,]\d+)?", str(n.get(src) or ""))
        if m:
            r.nutrients_per_serving[dst] = round(float(m.group().replace(",", ".")))


def from_simple(title: str, steps: list[str], ingredients: list[dict[str, Any]],
                **kw: Any) -> Recipe:
    """Generischer Einstieg für eigene Quellen.

    ingredients: [{"group": "Boden"} | {"name": .., "amount": .., "unit": ..} | {"line": "100 g Mehl"}]
    Ein Eintrag nur mit "group" beginnt eine neue Zutatengruppe.
    """
    english = kw.get("language", "").startswith("en")
    if english:
        kw.setdefault("serving_unit", "servings")
    r = Recipe(title=title[:80], **kw)
    group = None
    for z in ingredients:
        if "group" in z:
            group = IngredientGroup(name=z["group"])
            r.groups.append(group)
            continue
        if group is None:
            group = IngredientGroup(name="Ingredients" if english else "Zutaten")
            r.groups.append(group)
        if "line" in z:
            group.ingredients.append(parse_ingredient_line(z["line"], language=r.language))
        else:
            group.ingredients.append(map_ingredient(z["name"], z.get("amount"), z.get("unit"), language=r.language))
    for text in steps:
        r.steps.extend(translate_step(text, r.warnings, language=r.language))
    return r


__all__ = ["from_schema_org", "from_simple", "from_html", "find_schema_recipe", "Ingredient"]
