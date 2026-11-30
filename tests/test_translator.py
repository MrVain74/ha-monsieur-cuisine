import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "monsieur_cuisine"))

from mcbridge import build_payload, from_simple, parse_ingredient_line, parse_setting, translate_step  # noqa: E402


def test_simple_chain():
    s = parse_setting("30 Sek./Stufe 5")
    assert (s.time_s, s.speed, s.temperature, s.clockwise) == (30, 5, 0, True)


def test_full_chain_with_reverse():
    s = parse_setting("10 Min./100 °C/Linkslauf/Stufe 1")
    assert (s.time_s, s.temperature, s.clockwise, s.speed) == (600, 100, False, 1)


def test_minutes_and_seconds():
    assert parse_setting("1 Min. 30 Sek./Stufe 3").time_s == 90


def test_half_speed_rounds_up_with_warning():
    w = []
    assert parse_setting("20 Sek./Stufe 4,5", w).speed == 5
    assert w


def test_turbo_not_supported():
    w = []
    assert parse_setting("Turbo", w) is None and w


def test_step_split_kneading():
    w = []
    steps = translate_step(
        "Mandeln, Mandelmehl, Ei, 25 g Erythrit, Backpulver und Salz in den Mixtopf geben, Messbecher "
        "einsetzen und 30 Sek./Stufe 5 verkneten. Teig mit feuchten Händen in die Form drücken, ca. 2 cm "
        "Rand hochziehen.", w)
    assert steps[0].setting and steps[0].setting.time_s == 30 and steps[0].setting.speed == 5
    assert steps[0].title == "Verkneten"
    assert steps[1].setting is None and "Form drücken" in steps[1].description


def test_two_chains_in_step():
    steps = translate_step(
        "Quark, Skyr und Eier dazugeben und 40 Sek./Stufe 4 verrühren. Mit dem Spatel vom Rand nach unten "
        "schieben und nochmals 20 Sek./Stufe 4 rühren. Nicht länger rühren.", [])
    machine = [s.setting.time_s for s in steps if s.setting]
    assert machine == [40, 20]
    assert [s.title for s in steps] == ["Verrühren", "Nochmals rühren"]
    assert steps[-1].description.endswith("Nicht länger rühren.")  # Hinweis bleibt beim Schritt


def test_text_only():
    steps = translate_step("Bei 160 °C backen, bis die Mitte nur noch leicht wackelt.", [])
    assert len(steps) == 1 and steps[0].setting is None


def test_scale():
    steps = translate_step("250 g Zucker in den Mixtopf einwiegen.", [])
    assert steps[0].setting.mode == "scale" and steps[0].setting.weight == 250


def test_ingredient_lines():
    i = parse_ingredient_line("100 g Mandeln, gemahlen")
    assert (i.amount, i.unit, i.name) == ("100", "g", "Mandeln, gemahlen")
    i = parse_ingredient_line("1 TL Backpulver")
    assert (i.amount, i.unit) == ("1", "Tl")
    i = parse_ingredient_line("200 ml Milch")
    assert (i.amount, i.unit, i.name) == ("200", "", "Milch (ml)")
    i = parse_ingredient_line("2 Eier")
    assert (i.amount, i.unit, i.name) == ("2", "", "Eier")
    i = parse_ingredient_line("½ TL Salz")
    assert i.amount == "0.5"
    i = parse_ingredient_line("Salz und Pfeffer")
    assert (i.amount, i.name) == ("", "Salz und Pfeffer")


def test_payload_shape():
    r = from_simple("Test", ["Wasser 1 Min./50 °C/Stufe 1 erhitzen."], [{"line": "500 g Wasser"}], servings=1)
    p = build_payload(r)
    assert p["status"] == "draft" and p["deviceTypeIds"] == [13]
    step = p["servingSizes"][0]["steps"][0]
    assert step["mode"]["type"] == "customized"
    assert step["mode"]["deviceSettings"][0] == {"order": 0, "temperature": 50, "speed": 1, "time": 60, "clockwise": True}
    ing = p["servingSizes"][0]["ingredientGroups"][0]["ingredients"][0]
    assert ing == {"id": None, "name": "Wasser", "amount": "500", "unit": "g", "systemIngredientId": None,
                   "order": 0, "ingredientGroupId": None, "iconUrl": None}


def test_title_from_first_sentence():
    steps = translate_step("Boden vorbacken. Ofen danach auf 160 °C herunterdrehen.", [])
    assert steps[0].title == "Boden vorbacken"


def test_machine_title_before_dash():
    steps = translate_step("250 g Erythrit in den Mixtopf geben und 10 Sek./Stufe 10 fein pulverisieren – so löst er sich.", [])
    assert steps[0].title == "Fein pulverisieren"


def test_cyprus_recipe_from_html_to_preview_and_payload():
    import json
    from mcbridge import from_html

    source = {
        "@type": "Recipe", "name": "Lemon soup", "recipeYield": "Serves 6",
        "recipeIngredient": ["1½ cups stock", "1/2 tbsp olive oil", "2 large lemons", "0.5 kg carrots"],
        "recipeInstructions": [{"@type": "HowToSection", "itemListElement": [
            {"@type": "HowToStep", "text": "Weigh out 250 g carrots."},
            {"@type": "HowToStep", "text": "Blend for 30 seconds at speed 5."},
            {"@type": "HowToStep", "text": "Cook for 10 min/100 °C/reverse/speed 1."},
            {"@type": "HowToStep", "text": "Serve with lemon."}]}],
    }
    html = '<script type="application/ld+json">' + json.dumps({"@graph": [source]}) + '</script>'
    recipe = from_html(html, language="en-US")
    payload = build_payload(recipe)
    assert payload["languageLocale"] == "en-US"
    serving = payload["servingSizes"][0]
    assert (serving["amount"], serving["unit"]) == (6, "servings")
    group = serving["ingredientGroups"][0]
    assert group["name"] == "Ingredients"
    assert [(i["amount"], i["unit"], i["name"]) for i in group["ingredients"]] == [
        ("1.5", "", "stock (cups)"), ("0.5", "", "olive oil (tbsp)"),
        ("2", "", "large lemons"), ("500", "g", "carrots")]
    steps = serving["steps"]
    assert steps[0]["mode"]["deviceSettings"][0]["weight"] == 250
    assert steps[1]["mode"]["deviceSettings"][0]["time"] == 30
    assert steps[1]["title"] == "Blend"
    assert steps[2]["mode"]["deviceSettings"][0] == {
        "order": 0, "time": 600, "speed": 1, "temperature": 100, "clockwise": False}
    assert "mode" not in steps[3]
    assert "## Steps" in recipe.preview() and "speed 5" in recipe.preview()
    assert build_payload(recipe, existing={"languageLocale": "de-DE"})["languageLocale"] == "de-DE"


def test_english_instruction_boundaries():
    assert parse_setting("1 minute and 30 seconds at speed 3").time_s == 90
    assert parse_setting("10 minutes at 100 °C on reverse at speed 1").clockwise is False
    for text in ("Bake for 30 minutes at 160 °C.", "Do not blend at speed 5.",
                 "Mix at 212 °F on speed 3.", "Mix at speed 2 for about 3 minutes.",
                 "Use speed 3-5.", "Do not weigh 250 g flour."):
        steps = translate_step(text, [], language="en-US")
        assert all(s.setting is None for s in steps), text
        assert steps[0].description == text
