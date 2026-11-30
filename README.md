# Monsieur Cuisine for Home Assistant (unofficial)

<p align="center">
  <img src="custom_components/monsieur_cuisine/brand/icon.png" width="116" alt="Monsieur Cuisine (unofficial)">
</p>

<p align="center">
  <a href="https://github.com/MrVain74/ha-monsieur-cuisine/actions/workflows/tests.yml"><img src="https://github.com/MrVain74/ha-monsieur-cuisine/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <a href="https://github.com/MrVain74/ha-monsieur-cuisine/actions/workflows/hassfest.yml"><img src="https://github.com/MrVain74/ha-monsieur-cuisine/actions/workflows/hassfest.yml/badge.svg" alt="hassfest"></a>
  <img src="https://img.shields.io/badge/HACS-custom-41BDF5.svg" alt="HACS custom">
  <img src="https://img.shields.io/github/v/release/MrVain74/ha-monsieur-cuisine?sort=semver&display_name=tag" alt="Release">
  <img src="https://img.shields.io/github/license/MrVain74/ha-monsieur-cuisine" alt="License">
</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=MrVain74&repository=ha-monsieur-cuisine&category=integration"><img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Open in HACS"></a>
</p>

> ⚠️ **Unofficial.** Not affiliated with Lidl, SilverCrest or Tecpal. Uses the undocumented
> cloud interface of the Monsieur Cuisine app. May break at any time if the vendor changes things.
> For your own account only, gentle polling (max. 1 request/second, every 15 minutes).

**Cyprus (English) and Germany (German).** Choose your account region during setup. The Lidl sign-in page and the Home Assistant confirmation use the selected account language. Cyprus uses `en-CY` for sign-in and `en-US` for the Monsieur Cuisine recipe catalogue and new drafts. Germany uses `de-DE`. Existing entries retain their German settings until you select **Reconfigure** and sign in to the same account.

👉 **Setup guide:** [`docs/SETUP.md`](docs/SETUP.md) · **How it works:** [`docs/HOW-IT-WORKS.md`](docs/HOW-IT-WORKS.md) · Deutsch: [Einrichtung](docs/EINRICHTUNG.md) · [Funktionsweise](docs/FUNKTIONSWEISE.md)

## Recipes in Home Assistant

Open **Monsieur Cuisine** in the Home Assistant sidebar. Choose your account and Smart if prompted, search your own recipes by title, and select the recipe with its cover. Tap **Open on Smart**, then **Open** on the appliance. The panel shows the confirmation status. If a phone is the active controller, the connection checkbox lets you explicitly switch to HA.

To import a web recipe, paste its link, review the preview and choose **Save as draft**. For a new private recipe, review its ingredients and instructions, choose a cover photo and select **Save privately with image**. The manufacturer editor can finish existing drafts.

## Screenshots

> _Alpha: an example Home Assistant dashboard. To be replaced with shots from a guided recipe (recipe name, “Step N of M”, rising temperature)._

<p align="center">
  <img src="docs/images/dashboard-overview.png" width="760" alt="Dashboard: live cooking status and weekly planner">
</p>
<p align="center">
  <img src="docs/images/dashboard-shopping.png" width="760" alt="Dashboard: recipe, system and shopping list">
</p>

## What it does

| Feature | State |
|---|---|
| **Import a personal recipe** (`monsieur_cuisine.send_recipe`) from a schema.org recipe page or Recipe JSON | ✅ Preview the machine steps with `dry_run: true`, then save a draft in your Lidl account. |
| **Open a catalogue recipe on the Smart** (`monsieur_cuisine.open_recipe_on_smart`) | ✅ Tested on a paired MC Smart. Confirm **Open** on the appliance to display the recipe overview. Start cooking from that overview. |
| **Open a private recipe from My Recipes** | ✅ Tested on a paired MC Smart. After **Open** on the appliance, the Smart shows the private recipe with its cover and Home Assistant receives the acceptance. |
| **Step translator**: “30 sec/speed 5”, “10 min/100 °C/reverse/speed 1”, “weigh 250 g” → device values | ✅ |
| Sensor *Own recipes* | ✅ |
| Diagnostic *Cloud connection* | ✅ Latest status from the cloud device list, normally refreshed every 15 minutes. Cooking updates arrive separately. |
| Sign-in (Lidl login directly in Home Assistant) | ✅ setup dialog |
| **Live cooking status** (cooking state, mode, target temperature, speed, remaining time, recipe & step, preheating, scale) | ✅ via the cloud (gRPC push), decoded – for the MC Smart |
| **Recipe navigation** | Search your recipes, shopping list and weekly planner by title. Select a result to see its source and available serving or time information. The shopping list and weekly planner have their own addresses under `/mc-recipes`. Their **Back** button opens the recipe search with your query and selection in place. |
| **Shopping list** as a to-do list, **weekly planner** as a calendar | ✅ Tick off lines and delete free items; copy the open lines into another to-do list (`monsieur_cuisine.copy_shopping_list`). The planner is read-only. |
| **Finish a personal recipe with a picture** | New private recipes accept an original photo and landscape crop in the panel. The manufacturer editor remains available for existing drafts. |

## Entities

Set up on the device *Monsieur Cuisine*:

- **Sensors** (live while cooking): cooking state, mode, target temperature, speed, remaining time, recipe, step. Live values are available on the MC Smart; while the device is off they read *unavailable*.
- **Binary sensors**: preheating, scale active, cloud connection (diagnostic).
- **Sensor** *Recipe request* tracks the last request from Home Assistant for this Smart, including the recipe title and the appliance's acceptance or refusal.
- **Sensor** *Own recipes*: number of your own recipes.
- **To-do list** *Shopping list* and **calendar** *Weekly planner* from your account. Lines can be ticked off and free items deleted; the planner is read-only.

> The MC Smart sends a **command echo** over the cloud (setpoints, not measurements), so there is **no actual temperature, lid or error-code** value — confirmed by live testing. Those are only available locally at the device.

## Supported models

Only two Monsieur Cuisine models expose a live status over the cloud and are covered here:

| Model | Name | Live status |
|---|---|---|
| **MC3.0** | MC Smart | ✅ tested |
| **MC0.5** | MC Compact | ✅ format decoded, untested |
| MC2.0 | MC Connect | – not networked |
| MC1.1 | MC Plus | – not networked |

The integration reads status and account data, imports recipes into your account and can request a catalogue or privately saved recipe on a paired Smart. Cooking starts at the appliance.

### Open a recipe on the Smart

1. Open **Settings → Devices & services → Monsieur Cuisine → Configure** in Home Assistant on your phone. On the Smart, open **Settings → Connections**. Select **Scan the QR code with your phone** in HA and photograph the current code with its white border in view. If you have already copied the current QR text on your phone, choose **Enter QR text** on the same page.
2. In **Developer Tools → Actions**, choose **Open on Monsieur Cuisine Smart**. Enter the catalogue recipe ID or the `recipe-id` from the saved detail page under **My Recipes**. Select the account or Smart if you have several.
3. Select **Connect to Home Assistant if needed** when you want HA to use the active connection. The Smart supports one active controller. Switching can end the current phone connection. Pairing is retained. HA waits for the Smart to identify HA as the connected controller before requesting the recipe.
4. Choose **Open** or **Deny** before the countdown on the Smart expires. **Recipe request** reports the appliance's reply, or **No matching reply** when Home Assistant's observation window ends. The live cooking state updates when you enter the cooking guide.

For a favourite recipe, add a **Button** card to your dashboard. Set its tap action to **Perform action**, choose **Open on Monsieur Cuisine Smart** and enter the catalogue recipe ID once. Give the button the recipe's name. With Home Assistant actively connected, one tap asks the Smart to open that recipe. [Home Assistant button card](https://www.home-assistant.io/dashboards/button/)

## Example

```yaml
action: monsieur_cuisine.send_recipe
data:
  url: https://example.org/recipe/tomato-soup
  dry_run: true   # preview first
```

Response (shortened):

```yaml
title: Tomato soup
steps:
  - title: Chop
    setting: 5 sec / speed 5
  - title: Cook
    setting: 20 min / 100 °C / speed 1 / reverse
  - title: Stir in cream
    setting: null
warnings: []
```

Without `dry_run` the recipe is created as a **draft** in your account (`recipe_id` in the response).
Pass that ID to update the same draft. Updating a previously private recipe through this action saves it as a draft again.

## Translator limitations

- Turbo is not applied yet (kept as text, with a warning).
- The browning programme (**Roast** in the manufacturer editor) is applied when the instruction names it with exactly one time and one temperature, up to 14 minutes and 130 °C. Otherwise it stays a text step and the preview says why.
- A conditional instruction such as “if still firm, cook another 3 to 5 minutes” stays a text step.
- English recipes use the units of the manufacturer editor: g, tbsp, tsp, pinch and punnet. Other units are appended in brackets to the ingredient name.
- “Varoma” is applied as 120 °C – for steaming, pick the “Steam” program instead.
- Half speeds (e.g. 4.5) are rounded up.
- Units the Monsieur Cuisine editor doesn’t know (ml, packet, can …) are appended in brackets to the ingredient name.
- Difficulty is not part of schema.org recipe data. Imports use Medium. `recipeCategory` accepts a category name of the manufacturer editor in the account language, for example `Soups & stews` or `Suppen & Eintöpfe`.
- A private recipe needs a preparation time and a total time of at least 1 minute. Add `prepTime` to the recipe data when the source has none. The preview reports the gap.
- Everything detected is a **suggestion** – check it in the recipe before cooking.

## Installation (HACS, custom repository)

1. HACS → top right ⋮ → **Custom repositories** → this repo, category *Integration*.
2. Install “Monsieur Cuisine”, restart Home Assistant.
3. Settings → Devices & Services → Add integration → *Monsieur Cuisine*.

Lidl only ever hands the one-time code to an address compiled into the vendor
app (`lidl-com…://login/prod`), and a browser cannot pass that on to Home
Assistant – measured in Chrome, the redirect is **discarded silently** and the
address appears nowhere, not even in the address bar. Only something that may
read alongside the page can catch it, so there is **one** sign-in path:

- **The browser helper:** a tiny add-on from
  [`browser-helper/`](browser-helper/) catches the redirect and hands the code to
  the Home Assistant origin you saved in the extension options.
  The add-on may only read redirects from `accounts.lidl.com` and nothing else.

Your e-mail, password and the captcha always stay between you and Lidl; the
captcha is never bypassed.

Step-by-step: [`docs/SETUP.md`](docs/SETUP.md) (Deutsch: [`docs/EINRICHTUNG.md`](docs/EINRICHTUNG.md)).

## Testing & other models

Want to help? Bug reports and wishes go to the
[issues](https://github.com/MrVain74/ha-monsieur-cuisine/issues). Owners of other
models (MC Compact / Connect / Plus) can help add support by capturing a short
debug log – see [`docs/TESTING.md`](docs/TESTING.md) (Deutsch:
[`docs/TESTEN.md`](docs/TESTEN.md)).

## Development

```bash
python3 -m pytest tests            # translator and payload
python3 tools/mc_cli.py parse "10 min/100 °C/speed 1" --language en-US
python3 tools/mc_cli.py preview --schema recipe.json
```

The `mcbridge` library has no dependency on Home Assistant.

## Author

Built by **MrVain74** ([@MrVain74](https://github.com/MrVain74)). Unofficial, not affiliated with Lidl, SilverCrest or Tecpal. Thanks to everyone helping to test.

License: MIT
