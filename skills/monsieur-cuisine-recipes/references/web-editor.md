# Personal recipes in the manufacturer editor

Bind automation to the visible label, section, ingredient row and current step. The form assigns new input IDs as it renders.

Where each statement comes from:

- **Live website, read only (30 November 2026):** the English and German editor pages `…/en/create-recipe` and `…/de/create-recipe` in a signed-in Cyprus account, with every write request blocked in the browser. Labels, limits, lists and identifiers below.
- **Live save (November 2026):** one recipe entered by hand in the editor and one test copy imported through Home Assistant, both read back from **My Recipes**.
- **Local fixture:** the automated tests of the integration. They do not prove what the manufacturer accepts.

## Field map

Entry: **Create recipe** opens **Select device** with MC smart (preselected), MC compact, MC connect and MC plus, then **Create now**. The dialog warns that a later device change supports newer models only. The editor has **Save draft** and **Preview** at the top, four pages in the left list and **Previous** / **Next** below. Changing the page through the list sends nothing to the account.

| English | German | Type and limits |
| --- | --- | --- |
| Recipe Info | Rezeptdetails | Page 1 |
| Recipe Title* | Rezeptname* | Text, up to 86 characters |
| Description | Kurzbeschreibung | Text, up to 240 characters |
| Difficulty level*: Easy, Medium, Difficult | Schwierigkeit*: Einfach, Mittel, Schwer | One choice. Identifiers English 22, 16, 20 and German 142, 99, 104 |
| Serving Size* | Portionsgröße* | Number from 0 plus a unit. English units: serving, servings, glass, glasses, jar, jars, piece, pieces, slice, slices, bottle, bottles |
| Nutrients (Per Serving): Calories kCal, Protein g, Carbohydrates g, Fat g | Nährwerte (Pro Portion): Brennwert kcal, Eiweiß g, Kohlenhydrate g, Fett g | Optional whole numbers from 0 to 99999 |
| Category* | Kategorie* | List, see below |
| Cover photo*, Browse and select a file | Rezeptbild*, Durchsuchen und Datei hochladen | One JPG or PNG, 1560 × 945 pixels or larger, subject in the centre |
| Time | Zeit* | Page 2 |
| Preparation | Vorbereitung* | Hours 0 to 99, minutes 0 to 59. A private recipe needs at least 1 minute |
| Ready In* (preparation plus cooking) | Fertig in* (Vorbereitung und Kochen) | Hours 0 to 300, minutes 0 to 59 |
| Ingredients, Create Ingredient Group, General Ingredients | Zutaten*, Neue Gruppe erstellen, Allgemeine Zutaten | Page 3. Each row has name, amount and unit |
| Steps, Add a step | Schritte*, Schritt hinzufügen | Page 4 |
| Step Title* | Titel* | Text, up to 80 characters |
| Enable Mode / Scale / Turbo | Automatikprogramm hinzufügen / Waage / Turbo | Switch. Off shows the instructions, on shows the mode list |
| Instructions* | Anweisung* | Text, up to 240 characters, only without a mode |
| Close, Add | Schließen, Hinzufügen | Buttons of the step dialog. A column on the right assigns ingredients to the step |

Categories with identifiers, English then German: Food Processor 553 / 554 · Vegan 572 / 579 · Vegetarian 581 / Vegetarisch 588 · Sauces & dips 218 / Saucen & Dips 220 · Soups & stews 226 / Suppen & Eintöpfe 228 · Salads 234 / Salate 236 · Side dishes 242 / Beilagen 244 · Snacks 250 / 252 · Main courses 258 / Hauptgerichte 260 · Baby food 266 / Babynahrung 268 · Drinks 274 / Getränke 276 · One-Pot / All-in-One 282 / 284 · Desserts 306 / 308 · Baking 314 / Backen 316 · Breakfast 322 / Frühstück 324 · Dinner 330 / Abendessen 332 · Starters 338 / Vorspeisen 340 · Jams & jellies 346 / Marmelade & Gelee 348 · German cuisine 457 / Küche Deutsch 471 · French cuisine 458 / Küche Französisch 472 · Spanish cuisine 492 / Küche Spanisch 499 · Italian cuisine 460 / Küche Italienisch 473 · Polish cuisine 461 / Küche Polnisch 498.

Modes, English then German: Solid dough / Fester Teig · Soft dough / Weicher Teig · Liquid dough / Flüssiger Teig · Steam / Dampfgaren · Roast / Anbraten · Scale / Waage · Adapted cooking / Manuelles Kochen · Sous-vide · Slow-cook / Slow Cook · Cook eggs / Eier kochen · Pre-rinse / Vorspülen · Ferment / Fermentieren · Turbo · Cook rice / Reis kochen · Food Processor · Purée / Pürieren · Smoothie. A chosen mode has to be removed with the bin icon before another one can be selected. **Solid dough** asks for a preset time (minutes 0 to 99, seconds 0 to 59) and recommends at least 2 minutes. The fields of **Adapted cooking** and **Roast** are described under Machine steps.

Limits per mode, read from the editor's own definitions (30 November 2026):

| Mode | Stored values and limits |
| --- | --- |
| Solid dough, Soft dough | Time 45 to 240 seconds |
| Liquid dough | Time 45 to 360 seconds |
| Steam | Time up to 3600 seconds |
| Roast | Temperature 0, 37, then 40 to 130 °C in steps of 5. Time up to 840 seconds. No speed, no direction |
| Scale | Weight 5 to 5000 g, with instructions |
| Adapted cooking | Temperature as for Roast, time 1 to 5940 seconds, speed 1 to 10 with a lower limit at high temperature, turning left or right |
| Sous-vide | 40 to 85 °C, 15 to 720 minutes |
| Slow-cook | 37 to 95 °C, 15 to 480 minutes |
| Cook eggs | Size small, medium or large and texture soft, waxy soft or hard. Minutes: small 8, 9, 15 · medium 10, 12, 18 · large 11, 13, 18 |
| Pre-rinse | Short 1.5 minutes or long 5 minutes |
| Ferment | 37 to 65 °C, 30 to 720 minutes |
| Turbo | 1 to 20 seconds, with instructions |
| Cook rice | 1200 to 2400 seconds |
| Food Processor | 1 to 300 seconds |
| Purée, Smoothie | 30 to 120 seconds |

Ingredient units: English g, big pinch, big pinches, pinch, pinches, punnet, punnets, tbsp, tsp. German g, Beet, Beete, El, Msp., Prise, Prisen, Stück, Tl. Serving units in German: Portion, Portionen, Glas, Gläser, Stück, Stücke, Flasche, Flaschen. Preparation takes 1 to 5940 minutes, the total time 1 to 18000 minutes.

A saved recipe stores a text step with an empty mode, **Adapted cooking** as `customized` with time in seconds, speed, `clockwise` and temperature, and **Roast** as `roasting` with time in seconds and temperature.

## Enter or resume

In the account menu, open **My recipes** and look under **All**, **Draft** and **Private** for the intended title. Open an existing item and choose **Edit**. For a new recipe, the narrow layout puts **Create recipe** in the navigation menu. Select **MC smart** and **Create now**. The wizard has four pages. [English My Recipes](https://www.monsieur-cuisine.com/en/my-recipes/)

| Page | Fields and controls | Read back before continuing |
| --- | --- | --- |
| **1. Recipe Info** | **Recipe Title** (86 characters), **Description** (240), **Difficulty level**, **Serving Size** with amount and unit, optional nutrients per serving, **Category**, **Cover photo** | Check number and unit of servings, title, category and image. Use **Browse and select a file** for JPG or PNG. The site asks for at least 1560 × 945 px and a centred subject. In the crop dialog check the framing, set **This image was generated using AI** when applicable, then **Save**. |
| **2. Time** | **Preparation** and **Ready In**, each with hours and minutes | **Ready In** includes preparation and cooking. Identify an estimated preparation time as an estimate. |
| **3. Ingredients** | **General Ingredients** or a named group, then **Add Ingredients**. Each row has name, amount and unit. | Finish the names, fill the amounts and then set the units. Open **Steps** or **Preview** and compare every name, amount and unit. In the observed run, numbers typed alongside a new name appeared in the input but some disappeared on the next page. Entering quantities after the names were committed preserved them. |
| **4. Steps** | **Add a step**, **Step Title** (80 characters), **Instructions** (240), **Enable Mode / Scale / Turbo** and **Add** | Use a text step for adding ingredients, checking doneness or conditional extra time. When a device setting is needed, select the mode before writing instructions. Enabling a mode after typing instructions asks to discard them. Put necessary preparation in the preceding text step or in the machine-step title. |

The tested English unit menu offered grams, tablespoons, teaspoons, pinches and punnets. For a unit missing from the current menu, keep the quantity numeric and add the unit to the ingredient name, such as `vegetable stock (ml)` with amount `500`. The saved recipe preserved `0.5 tbsp`, `0.5 tsp` and `0.125 tsp`. Leave quantities such as parsley to taste unquantified when the recipe specifies them that way.

## Machine steps

**Adapted cooking** exposes a temperature slider, separate minute and second fields, a speed slider, and **Turn Left** / **Turn Right**. Read the value printed next to each slider and the active direction. After **Add**, the step summary displays temperature, time, speed and direction. Zero degrees on a chopping step means no heating was requested.

**Roast** exposes temperature and time. The Smart's browning programme controls rotation and speed. Separate the ingredient addition from the programme when the cook needs to fit the lid or change the measuring cup. A test recipe produced 4 minutes and 3 minutes at 130 °C in two independent **Roast** steps. Use settings from the particular recipe. [Smart manual, section 12.3](https://manuals.sit-connect.com/public/articlemanual/ac8d0352-2f6c-49dc-80fa-4c7c69527033.pdf#page=69)

## Preview and save privately

1. Open **Preview**. Compare the title, cover, appliance, portions, category, times, ingredients and every machine step with the source. Check any optional extra time remains a decision for the cook.
2. In the narrow preview layout the checkmark at the top right opens **Complete Recipe**. The adjacent icon saves a draft. Select **Save to Private**, verify that this card alone is selected, then click **Confirm and Save** once. Public submission uses the separate **Submit for Approval** card.
   In the wide layout the same control is the **Complete Recipe** button next to **Save draft**. For a draft, start from **My Recipes**, the menu with three dots on the card and **Edit**.
3. Wait for **My Recipes** and the **Private** badge. Open the saved card in a fresh page view. Check the title, image, times, ingredient quantities and settings again. The English private detail page exposed a numeric `recipe-id` query parameter. Match the HA result to that same recipe before treating an opening request as successful.
