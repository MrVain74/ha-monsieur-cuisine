"""Datenmodell für Rezepte des Monsieur Cuisine Smart.

Bewusst ohne Home-Assistant-Abhängigkeit, damit die Bibliothek auch per
Kommandozeile und in Tests nutzbar ist.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# Geräte-IDs von Tecpal (deviceTypeIds)
DEVICE_MC_SMART = 13  # "MC3.0"

# Schwierigkeit (complexityId) – bisher nur "Mittel" belegt
COMPLEXITY_MEDIUM = 99

# The identifiers differ per catalogue language. Both sets were read from the
# manufacturer's recipe editor on 30 November 2026. The service answers an
# identifier of another language with HTTP 403, code 40009 "Invalid complexity".
COMPLEXITY_EN = {"easy": 22, "medium": 16, "difficult": 20}
COMPLEXITY_DE = {"einfach": 142, "mittel": COMPLEXITY_MEDIUM, "schwer": 104}
CATEGORIES_DE = {
    "food processor": 554, "vegan": 579, "vegetarisch": 588, "saucen & dips": 220, "suppen & eintöpfe": 228,
    "salate": 236, "beilagen": 244, "snacks": 252, "hauptgerichte": 260, "babynahrung": 268, "getränke": 276,
    "one-pot / all-in-one": 284, "desserts": 308, "backen": 316, "frühstück": 324, "abendessen": 332,
    "vorspeisen": 340, "marmelade & gelee": 348, "küche deutsch": 471, "küche französisch": 472,
    "küche spanisch": 499, "küche italienisch": 473, "küche polnisch": 498,
}
CATEGORIES_EN = {
    "food processor": 553, "vegan": 572, "vegetarian": 581, "sauces & dips": 218, "soups & stews": 226,
    "salads": 234, "side dishes": 242, "snacks": 250, "main courses": 258, "baby food": 266, "drinks": 274,
    "one-pot / all-in-one": 282, "desserts": 306, "baking": 314, "breakfast": 322, "dinner": 330,
    "starters": 338, "jams & jellies": 346, "german cuisine": 457, "french cuisine": 458,
    "spanish cuisine": 492, "italian cuisine": 460, "polish cuisine": 461,
}

# Grenzen aus dem Website-Editor
MAX_TITLE = 80
MAX_DESCRIPTION = 240
MAX_RECIPE_DESCRIPTION = 240

# Temperatur- und Stufenbereich des MC Smart
MAX_TEMPERATURE = 130
MAX_SPEED = 10


@dataclass
class MachineSetting:
    """Eine Geräteeinstellung für einen Schritt.

    mode:
      "customized" – Manuelles Kochen (time, speed, temperature, clockwise)
      "scale"      – Waage (weight)
      "roasting":    Anbraten / Roast (time, temperature); the Smart sets speed and direction
    """

    mode: str = "customized"
    time_s: int = 0
    speed: int = 0
    temperature: int = 0
    clockwise: bool = True
    weight: int = 0

    def describe(self, language: str = "de-DE") -> str:
        english = language.startswith("en")
        if self.mode == "scale":
            return f"Weigh {self.weight} g" if english else f"Waage {self.weight} g"
        parts = ["Roast" if english else "Anbraten"] if self.mode == "roasting" else []
        if self.time_s:
            m, s = divmod(self.time_s, 60)
            minutes, seconds = ("min", "sec") if english else ("Min.", "Sek.")
            parts.append(" ".join(f"{value} {unit}" for value, unit in ((m, minutes), (s, seconds)) if value))
        if self.temperature:
            parts.append(f"{self.temperature} °C")
        if self.mode == "roasting":
            return " / ".join(parts)
        parts.append(f"speed {self.speed}" if english else f"Stufe {self.speed}")
        if not self.clockwise:
            parts.append("reverse" if english else "Linkslauf")
        return " / ".join(parts)


@dataclass
class Step:
    title: str
    description: str = ""
    setting: MachineSetting | None = None


@dataclass
class Ingredient:
    name: str
    amount: str = ""
    unit: str = ""


@dataclass
class IngredientGroup:
    name: str
    ingredients: list[Ingredient] = field(default_factory=list)


@dataclass
class Recipe:
    title: str
    description: str = ""
    servings: int = 4
    serving_unit: str = "Portionen"
    preparation_min: int = 0
    ready_in_min: int = 0
    category_ids: list[int] = field(default_factory=list)
    complexity_id: int = COMPLEXITY_MEDIUM
    nutrients_per_serving: dict[str, float] = field(default_factory=dict)  # kcal, protein, carbohydrate, fat
    groups: list[IngredientGroup] = field(default_factory=list)
    steps: list[Step] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    language: str = "de-DE"

    def preview(self) -> str:
        """Lesbare Vorschau, z. B. für die Kommandozeile."""
        english = self.language.startswith("en")
        timing = (f"prep {self.preparation_min} min · ready in {self.ready_in_min} min" if english else
                  f"Vorbereitung {self.preparation_min} Min. · fertig in {self.ready_in_min} Min.")
        lines = [f"# {self.title}", self.description, "", f"{self.servings} {self.serving_unit} · {timing}", ""]
        for g in self.groups:
            lines.append(f"## {g.name}")
            for i in g.ingredients:
                lines.append(f"- {i.amount} {i.unit} {i.name}".replace("  ", " ").strip())
            lines.append("")
        lines.append("## Steps" if english else "## Schritte")
        for n, s in enumerate(self.steps, 1):
            tag = f"  [{s.setting.describe(self.language)}]" if s.setting else ""
            lines.append(f"{n}. {s.title}{tag}")
            if s.description:
                lines.append(f"   {s.description}")
        if self.warnings:
            lines += ["", "## Notes" if english else "## Hinweise"] + [f"- {w}" for w in self.warnings]
        return "\n".join(lines)
