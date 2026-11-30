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
        ("1.5", "", "stock (cups)"), ("0.5", "tbsp", "olive oil"),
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


def test_cy_de_mass_volume_and_spoons():
    for language, line, expected in (
        ("en-US", "½ kg flour", ("500", "g", "flour")),
        ("en-US", "1/8 tbsp oil", ("0.125", "tbsp", "oil")),
        ("en-US", "1 cup milk", ("1", "", "milk (cup)")),
        ("de-DE", "1,5 l Milch", ("1.5", "", "Milch (l)")),
        ("de-DE", "2 EL Öl", ("2", "El", "Öl")),
        ("de-DE", "1 TL Salz", ("1", "Tl", "Salz")),
        ("de-DE", "1-2 kg Mehl", ("", "", "1-2 kg Mehl")),
    ):
        ingredient = parse_ingredient_line(line, language=language)
        assert (ingredient.amount, ingredient.unit, ingredient.name) == expected

    for language, valid, ambiguous in (
        ("en-US", "Weigh out ½ kg flour.", ["Weigh 1 cup milk.", "Weigh 2 tbsp oil.", "Weigh 1/2 g salt."]),
        ("de-DE", "0,5 kg Mehl einwiegen.", ["1,5 l Milch einwiegen.", "1-2 g Salz einwiegen.",
                                           "1 EL Öl und 20 g Mehl einwiegen."]),
    ):
        assert translate_step(valid, [], language=language)[0].setting.weight == 500
        for sentence in ambiguous:
            step, = translate_step(sentence, [], language=language)
            assert step.setting is None and step.description == sentence


def test_review_flags_missing_halloumi_and_keeps_long_instruction():
    from mcbridge.sources import from_schema_org
    instruction = "Add peas and " + "stir gently " * 40 + "then serve."
    recipe = from_schema_org({"name":"Halloumi with peas","recipeIngredient":["1 cup peas"],
                              "recipeInstructions":instruction}, language="en-US")
    assert any("halloumi" in w.lower() for w in recipe.warnings)
    assert "then serve." in recipe.steps[-1].description


def test_source_step_names_title_the_machine_setting_or_the_first_part():
    from mcbridge import from_schema_org
    recipe = from_schema_org({"name": "Soup", "recipeYield": "2", "recipeIngredient": ["500 g potatoes"],
        "recipeInstructions": [
            {"@type": "HowToStep", "name": "Prepare the vegetables", "text": "Peel the potatoes."},
            {"@type": "HowToStep", "name": "Chop the onion",
             "text": "Chop the onion for 5 seconds/speed 5. Once the blade stops, scrape down the sides."},
            {"@type": "HowToStep", "name": "Cook the potatoes",
             "text": "Add the potatoes and stock. Cook the soup for 25 minutes/100 °C/speed 1/reverse."},
            {"@type": "HowToStep", "name": "Blend twice",
             "text": "Blend for 10 seconds/speed 5. Rest the soup. Blend for 20 seconds/speed 8."},
            {"@type": "HowToStep", "name": "Check a potato",
             "text": "If still firm, cook for another 3 to 5 minutes at 100 °C in reverse at the first speed setting."},
            {"@type": "HowToStep", "name": "Serve with parsley.", "text": "Serve with parsley."},
            {"@type": "HowToStep", "name": "N" * 120, "text": "Taste the soup."},
            {"@type": "HowToStep", "name": "Only a name"},
            "Ladle into bowls."]}, language="en-US")
    assert [(step.title, bool(step.setting)) for step in recipe.steps] == [
        ("Prepare the vegetables", False),
        ("Chop the onion", True), ("Once the blade stops", False),
        ("Add the potatoes and stock", False), ("Cook the potatoes", True),
        ("Blend twice", True), ("Rest the soup", False), ("Blend", True),
        ("Check a potato", False),
        ("Serve with parsley", False),
        ("N" * 80, False),
        ("Only a name", False),
        ("Ladle into bowls", False)]


def test_preparation_time_comes_from_the_source_or_is_reported_missing():
    from mcbridge import from_schema_org
    base = {"name": "Soup", "recipeYield": "2", "recipeIngredient": ["500 g potatoes"],
            "recipeInstructions": ["Peel the potatoes."]}
    stated = from_schema_org({**base, "prepTime": "PT10M", "totalTime": "PT50M"}, language="en-US")
    assert (stated.preparation_min, stated.ready_in_min) == (10, 50)
    assert not any("Preparation time" in w for w in stated.warnings)
    derived = from_schema_org({**base, "cookTime": "PT35M", "totalTime": "PT50M"}, language="en-US")
    assert (derived.preparation_min, derived.ready_in_min) == (15, 50)
    for times in ({"totalTime": "PT50M"}, {"cookTime": "PT50M"}, {"cookTime": "PT50M", "totalTime": "PT50M"},
                  {"cookTime": "PT60M", "totalTime": "PT50M"}, {}):
        missing = from_schema_org({**base, **times}, language="en-US")
        assert missing.preparation_min == 0
        assert sum("Preparation time missing" in w for w in missing.warnings) == 1
    german = from_schema_org({**base, "totalTime": "PT50M"}, language="de-DE")
    assert sum("Vorbereitungszeit fehlt" in w for w in german.warnings) == 1


def test_english_recipes_use_the_english_difficulty_and_category_identifiers():
    from mcbridge import from_schema_org
    base = {"name": "Soup", "recipeYield": "2", "prepTime": "PT5M", "totalTime": "PT20M",
            "recipeIngredient": ["500 g potatoes"], "recipeInstructions": ["Peel the potatoes."]}
    plain = from_schema_org(base, language="en-US")
    assert plain.complexity_id == 16 and plain.category_ids == []
    assert "Difficulty is not part of the recipe data. Medium is used." in plain.warnings
    assert any(w.startswith("No category.") for w in plain.warnings)
    soup = from_schema_org({**base, "recipeCategory": "Soups and  Stews"}, language="en-US")
    assert soup.category_ids == [226] and not any(w.startswith("No category.") for w in soup.warnings)
    assert build_payload(soup, status="private-publish")["complexityId"] == 16
    assert build_payload(soup, status="private-publish")["categoryIds"] == [226]
    several = from_schema_org({**base, "recipeCategory": ["Dinner", "dinner", "Street food"]}, language="en-US")
    assert several.category_ids == [330]
    assert "Category not available in the manufacturer editor: Street food" in several.warnings
    german = from_schema_org({**base, "recipeCategory": ["Suppen und Eintöpfe", "Dinner"]}, language="de-DE")
    assert german.complexity_id == 99 and german.category_ids == [228]
    assert "Kategorie im Hersteller-Editor nicht vorhanden: Dinner" in german.warnings
    assert "Die Schwierigkeit steht nicht in den Rezeptdaten. Es wird Mittel verwendet." in german.warnings
    assert any(w.startswith("Keine Kategorie.") for w in from_schema_org(base, language="de-DE").warnings)


def test_browning_with_one_time_and_temperature_becomes_a_roast_step():
    from mcbridge import from_schema_org
    recipe = from_schema_org({"name": "Soup", "recipeYield": "2", "prepTime": "PT5M", "totalTime": "PT20M",
        "recipeIngredient": ["50 g bacon", "½ tsp salt", "2 teaspoons oil", "1 pinch pepper", "500 ml stock"],
        "recipeInstructions": [
            {"@type": "HowToStep", "name": "Brown the bacon", "text": "Add the bacon and take out the measuring cup. "
             "Select the browning programme on the Smart and set it to 4 minutes at 130 °C."},
            "With the measuring cup out, use the roast button for another 3 minutes at 120 °C.",
            "If still pale, use the browning programme for another 2 minutes at 130 °C.",
            "Use the browning programme for 2 to 3 minutes at 130 °C.",
            "Sauté with the roast button/3 minutes.",
            "Use the browning programme for 20 minutes at 130 °C.",
            "Use the browning programme for 3 minutes at 128 °C."]}, language="en-US")
    settings = [(s.title, s.setting and (s.setting.mode, s.setting.time_s, s.setting.temperature)) for s in recipe.steps]
    assert settings[:3] == [("Add the bacon and take out the measuring cup", None),
                            ("Brown the bacon", ("roasting", 240, 130)),
                            ("With the measuring cup out", ("roasting", 180, 120))]
    assert all(setting is None for _, setting in settings[3:]) and len(settings) == 8
    assert sum("Browning stays a text step" in w for w in recipe.warnings) == 5
    assert recipe.steps[1].setting.describe("en-US") == "Roast / 4 min / 130 °C"
    steps = build_payload(recipe)["servingSizes"][0]["steps"]
    assert steps[1]["mode"] == {"type": "roasting", "modeSetting": None,
                                "deviceSettings": [{"order": 0, "temperature": 130, "time": 240}]}
    units = [(i["amount"], i["unit"], i["name"])
             for i in build_payload(recipe)["servingSizes"][0]["ingredientGroups"][0]["ingredients"]]
    assert units == [("50", "g", "bacon"), ("0.5", "tsp", "salt"), ("2", "tsp", "oil"),
                     ("1", "pinch", "pepper"), ("500", "", "stock (ml)")]
    german = from_schema_org({"name": "Suppe", "recipeYield": "2", "recipeIngredient": ["50 g Speck"],
        "recipeInstructions": ["Mit der Anbraten-Taste 3 Minuten bei 130 °C anbraten."]}, language="de-DE")
    assert german.steps[0].setting.describe("de-DE") == "Anbraten / 3 Min. / 130 °C"
