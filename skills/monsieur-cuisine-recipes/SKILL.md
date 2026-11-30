---
name: monsieur-cuisine-recipes
description: Prepare a personal recipe for Monsieur Cuisine Smart, check its machine steps, save it privately with a cover photo, request that a paired Smart open it through Home Assistant, or carry the weekly shopping list into the household's own to-do list.
---

# Monsieur Cuisine recipes

Use the user's connected Monsieur Cuisine account and the kitchen device they selected. The Cyprus integration uses English recipe data (`en-US`) with an English Cyprus login (`en-CY`). The German integration uses `de-DE`. Preserve the source quantities, servings and cooking conditions in the requested language.

## Prepare and check

1. Use the user's recipe URL or prepare a schema.org `Recipe` with a title, yield, ingredients, instructions and known times. For a request to find a recipe, show the title and source before importing the chosen result. Reuse an existing cover photo when available.
2. In Home Assistant, select **Monsieur Cuisine: Send recipe** (`monsieur_cuisine.send_recipe`). Supply either `recipe` or `url`, select the account when needed and turn on `dry_run`. Read the returned title, steps, machine settings and warnings. A single source instruction can become several Smart steps. Check seconds versus minutes, speed, target temperature, left/right rotation and conditional cooking time against the original.
3. For a requested account import, use the same checked recipe and account. With an existing draft, pass its `recipe_id`. Without an ID, the action creates a draft. If the response is lost, look in **My Recipes** by title before repeating. Updating a previously private recipe through this action returns it to draft.

## Recipe data the import needs

The preview lists every gap as a note. Close each one in the recipe data and request a new preview before saving. These rules come from a private import tested in November 2026.

| Field in the schema.org recipe | What the import does | Why |
| --- | --- | --- |
| `prepTime` and `totalTime` (ISO 8601, for example `PT10M`) | Required for **Save privately with image**. With `totalTime` and `cookTime` alone, the preparation time is their difference. | The manufacturer refuses a private recipe with a preparation time below 1 minute (HTTP 400, code 40004). State an estimated preparation time as an estimate. |
| `recipeCategory` | A category name of the manufacturer editor in the account language, for example `Soups & stews` or `Suppen & Eintöpfe`. Unknown names produce a note. | The editor marks the category as required. [Category names](references/web-editor.md) |
| Difficulty | Not part of schema.org. The import uses Medium and says so. Change it in the manufacturer editor when the source states another level. | The identifiers differ per language. A German identifier in an English account returns HTTP 403, code 40009. |
| `HowToStep` with `name` and `text` | The name becomes the step title. When one instruction becomes several steps, the name titles its single machine setting, otherwise its first part. Other parts get a title made from their first sentence. | Read every generated title in the preview. |
| Machine settings in the text | Write one chain per setting: `25 minutes/100 °C/speed 1/reverse`, `5 seconds/speed 5`. The import turns it into **Adapted cooking**. `Weigh 250 g flour` becomes a **Scale** step. | A conditional instruction such as “if still firm, cook another 3 to 5 minutes” stays text. The cook decides at the appliance. |
| Browning | Name the programme with exactly one time and one temperature: `use the browning programme for 3 minutes at 130 °C`, `use the roast button for 4 minutes at 130 °C`, German `mit der Anbraten-Taste 3 Minuten bei 130 °C`. The import turns it into a **Roast** step (up to 14 minutes, up to 130 °C). | A conditional, ranged or incomplete instruction stays text and the preview names it. The stored form was read from a recipe saved in the manufacturer editor. |
| Ingredient units | German: g, El, Tl, Prise, Prisen, Msp., Stück. English: g, tbsp, tsp, pinch, pinches, punnet, punnets. Other units go into the name in brackets, for example `vegetable stock (ml)` with amount `500`. | Compare each amount with the source. A quantity written inside the name, such as `Black pepper (⅛ tsp)`, has no amount. Write `⅛ tsp black pepper` instead. |

### Write for the Smart display

- State each amount and unit where the cook adds the ingredient, including fractions and divided amounts. For example, write “Add 500 g potatoes and 500 ml vegetable stock.” Preserve “to taste” and any total limit across steps. Match quantities to the selected serving variant. Verify each offered variant individually before promising another batch size.
- Use short sentences and a short action title. Keep lid, measuring cup, fill line, cut size and conditional doneness instructions at the point of use. On a machine step the Smart shows settings, so put any essential addition in its visible title or the preceding text step.
- When creating a cover, frame the entire dish with 10 to 15 percent clear space on **each** side, measured against the final crop width or height. Use natural surrounding surface as the margin. Check the landscape cover and thumbnail separately. Keep the centre visually quiet enough for white step text over the image.

### Write steps the way official recipes do

One official recipe (Hungarian goulash soup, read on 30 November 2026) has 26 guided steps and shows the house style. One recipe is a narrow base, so treat this as a guide and keep the settings of the particular source.

- One action per step in plain words: “Add the onions to the blender jug.” “Decant and set aside.” “Season to taste with salt and pepper.”
- Each weighed addition is its own **Scale** step with the target weight.
- Machine steps stand alone. The measuring beaker gets its own steps: remove it before browning, insert it before cooking.
- Chopping: 0 °C, 8 seconds, speed 6, turning right. Melting fat: 130 °C, 1 minute, speed 1, turning right.
- Browning: **Roast** at 130 °C for 2 to 3 minutes after each addition.
- Cooking food in pieces: 100 °C, speed 1, turning left (reverse). A short final mix: 0 °C, 15 seconds, speed 1, turning left.
- The same recipe in text form writes `chop for 8 seconds/speed setting 6` and `simmer with the reverse button/40 minutes/speed setting 1/100 °C`.

## Finish a private recipe

Open the existing draft in the manufacturer's signed-in **My Recipes**. Alternatively, create it in the web editor when the user wants to enter it there. Follow the [tested editor fields and checks](references/web-editor.md) for device selection, quantities, machine modes, cover cropping and private saving. If an account already contains a matching recipe, inspect its ID, status and contents before editing or creating another copy.

Household users can open **Monsieur Cuisine** in the Home Assistant sidebar to search their own recipes, preview a link, save a draft and request an opening on their paired Smart. Private completion with a cover uses the manufacturer editor. A connected browser can fill the same form for the user. Where an authorized browser or form-filling assistant is available, it may handle these fields in the user's signed-in session. Check which actions the installed tool actually exposes. A review or health tool does not fill fields. Apply the same preview and saved-record checks to either browser path.

## Open the recipe on the Smart

1. In **My Recipes**, check the private status, cover and recipe title after reopening the saved item. Record its numeric ID from the saved detail page. Use the selected Smart's **Recipe request** sensor to read any existing request and last reported controller.
2. For a requested handoff, use **Open on Monsieur Cuisine Smart** (`monsieur_cuisine.open_recipe_on_smart`) with `recipe_id`. Select the intended device and account when there are several. **Connect to Home Assistant if needed** can replace an active phone connection. Account for that change before enabling it.
3. Make one opening request. The Smart asks the person present to choose **Open** or **Deny**. Match the recipe ID and title in the **Recipe request** sensor before reporting `awaiting_confirmation`, `accepted`, `declined` or `no_reply`. An earlier accepted request for another title is irrelevant. An ambiguous delivery calls for checking the sensor and the display before any retry.
4. Report what was saved in the account, what HA received from the Smart, and what the person saw on the display. Cooking starts at the appliance. Versions through 0.6.4 read the public catalogue when opening a recipe. In 0.6.5 the action can also look up a privately saved recipe through its owner's account. If the lookup fails, preserve the private recipe and check the selected account and the original `recipe-id` before another request.

## Search and preview from Claude or Codex

For a request such as “Find three meat-free halloumi recipes for two, ready in 30 minutes”, return the source link, language, servings and documented total time for each match. For “Zeig mir die Vorschau für das zweite Rezept”, carry forward the chosen source and account. If servings or duration are missing, say which constraint still needs checking. Original recipe text may be in a different language from the account.

With a connected HA-MCP client, call `ha_call_service` with domain `monsieur_cuisine`, service `send_recipe`, `return_response: true` and data containing the chosen `config_entry_id`, the source `url` or structured `recipe`, and `dry_run: true`. Read `service_response`. Compare any weighed amount with the ingredient unit and keep an ambiguous volume as an instruction. Before saving, bind the reviewed structured recipe to the selected account. A URL fetched again can return different content. If only a URL is available, use the native HA panel's reviewed draft workflow. An incomplete result after a create operation requires checking the existing drafts before another create.

For “Was steht morgen im Wochenplan?”, use the user's Monsieur Cuisine calendar and the local day in the HA time zone. For the shopping list, distinguish open and completed items. Use the remaining-time sensor for a countdown and report the last device update when its freshness is in doubt. A household can use the same calendar, to-do list and recipe panel directly in HA.

## Weekly shopping into the household's list

The Monsieur Cuisine list stays the source: recipes on the weekly plan put their ingredients there. Ask once which list the household actually shops from and in which languages, or read it from the user's own notes. Household names, lists and shops never go into this repository.

**A to-do list in Home Assistant.** Call `monsieur_cuisine.copy_shopping_list` with `target` (a to-do list that stores descriptions, for example Local To-do), first with `dry_run: true`, then without. The response counts `added`, `updated`, `unchanged`, `skipped_staples` and lists `problems`. Open lines are copied with the same totals the panel shows. Lines already ticked off in Monsieur Cuisine are bought and stay out. Staples (salt, oil, dried herbs) stay out unless `include_staples: true`. Each copied item carries `monsieur-cuisine:<account>:<ingredient>` and the last copied text in its description. A repeated copy updates and reopens an item only when the quantity changed; a name the household changed or a tick set in that list stays otherwise. The same ingredient filed under two categories becomes one item. A `missing` problem names a line without an ingredient name, a `collision` two items of the target list with the same marker; both need a person's decision. The recipe panel offers the same as **Copy to to-do list** on the shopping tab.

**The Monsieur Cuisine list itself.** In Home Assistant its lines can be ticked off (the tick reaches the companion app too) and free items deleted. A recipe ingredient leaves the list only with its recipe: **Remove recipe from list** in the panel's **By recipe** view. **Clear shopping list** empties it after a second tap. Ask before removing or clearing anything the household still uses.

**Another list, for example a reminders app through its own connector.** Read the list's current items first and edit existing items by their ID instead of adding a second list or duplicates. Then:
- One item per purchase. Add up the same ingredient in the same unit; keep the recipe amount, the total needed and the pack to buy as separate facts. A household quantity without weight (one celeriac) stays a count.
- Name each item in every language the household shops in, and keep notes in that language too.
- Offer an alternative only with its ratio and its limits (another squash for Hokkaido at the same cleaned weight; stock cubes as the liquid needed plus the dosage printed on that product). Never claim a universal 1:1 swap. One substitute that covers two lines is bought once (streaky bacon for diced bacon and smoked pork belly together).
- Keep staples in a separate group or leave them out as the household prefers.
- Keep "listed online", "orderable" and "in stock at that branch" apart. Nothing is ordered or bought.
- After writing, read the list back and report what changed. Leave no tool signature in item notes.

## Reviewed private import in HA

Use the same workflow in Claude, Codex or a ChatGPT client that already has authorized access to these HA actions. Without that connection, for example in ChatGPT without HA access, provide a schema.org Recipe JSON with the fields above for the household to paste into **Recipes → Recipe data (JSON)** in HA. **Review changes** shows the preview and its notes there. The recipe panel accepts a web link as well.

Compare the complete original instructions, ingredients, yield, preparation, accessories and machine settings with the preview. Look for ingredients named only in the title, omitted finishing steps and ungrounded temperature, speed or time. Word matching produces review hints and cannot establish culinary correctness. After edits request a new preview. Save a draft or pick an authorized photo (JPG or PNG, at least 1560 × 945 pixels), inspect the crop, mark AI-generated artwork where appropriate and choose **Save privately with image**. The panel saves the new recipe twice: the manufacturer keeps a first save as a draft and the second makes it private. The message **Private recipe verified** with the recipe number confirms status, title, both images, ingredients and steps. This path created a private recipe in a Cyprus account on 30 November 2026. After **Private recipe verification incomplete**, open **My Recipes**: a recipe that is still a draft can be finished there with **Edit**, **Preview**, **Complete Recipe**, **Save to Private** and **Confirm and Save**. Do not save again from HA. For an original generated image, obtain the user's provider choice and spending limit first. Keep generation optional. The private import creates a new recipe. After an uncertain response, look up the saved title before another create.

For external recipe discovery show sources, language, servings and documented time. The native panel also searches the localized MC catalogue, community recipes and accessible favourites. A favourite can also be an own or catalogue recipe. An unavailable source is shown in the results. No kitchen appliance action is necessary to verify a private recipe save.
