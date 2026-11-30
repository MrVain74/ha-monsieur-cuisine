# Setup – Monsieur Cuisine for Home Assistant (Alpha)

🌐 **English** · [Deutsch](EINRICHTUNG.md)

> **Unofficial.** Not affiliated with Lidl, SilverCrest or Tecpal. Uses the
> undocumented cloud interface of the Monsieur Cuisine app – for your **own account**
> only. May break at any time if the vendor changes things. Alpha test – feedback welcome.

## What you need
- Home Assistant (current), with [HACS](https://hacs.xyz).
- A **Monsieur Cuisine account** and a paired **Monsieur Cuisine Smart**.
- A **browser on a computer** for the one-time sign-in.
- The small **browser helper** from `browser-helper/`. It is **required** for the
  one-time sign-in – without it the login code never reaches Home Assistant
  (reason below).

## 1. Install via HACS (custom repository)
1. HACS → top right **⋮** → **Custom repositories**.
2. Repository: `https://github.com/MrVain74/ha-monsieur-cuisine`, category **Integration**, add.
3. In HACS, search for **"Monsieur Cuisine"** and **download** it.
4. **Restart Home Assistant**.

## 2. Add the integration
1. Settings → **Devices & Services** → **Add Integration**.
2. Search for **"Monsieur Cuisine"** and select it.

## 3. Sign in with Lidl
There is exactly **one** way, and after the one-time helper install it runs
through without a click.

> **Why a helper program is needed:** Lidl sends the login code only to an
> address hard-compiled into the vendor app (`lidl-com…://login/prod`). A browser
> cannot hand this address on to Home Assistant – measured in Chrome: the
> redirect is **silently discarded**, the address appears nowhere, not even in the
> address bar. So only something that can read *alongside* the page can capture it
> – hence the small browser helper.

1. Install the **browser helper** once – guide in
   [`../browser-helper/README.md`](../browser-helper/README.md), about a minute.
2. In Home Assistant, choose **Cyprus (English)**. In the browser helper options, save the trusted Home Assistant address shown in the setup form. Return to Home Assistant and click **Submit**.
3. Now click **Open website** at the bottom and sign in with Lidl: you enter
   **email, password and captcha** yourself.
4. The helper passes the login code to Home Assistant automatically. The dialog
   **closes on its own** and the device is set up.

The helper may only read redirects from `accounts.lidl.com` and nothing else.
Your password and captcha stay entirely between you and Lidl.

### Verify a Cyprus account

If you have an existing integration entry, keep it and use **Reconfigure** to select Cyprus. After sign-in, compare a known recipe ingredient and a custom item with the app's shopping list, including their checked status. Open the HA calendar on a date with a known planned recipe. Set the HA time zone to **Asia/Nicosia** if that is your home time zone. An unavailable source indicates a failed read. A successful read with zero items is an empty list.

For an English import, run **monsieur_cuisine.send_recipe** with **dry_run: true** first. A schema.org page or JSON recipe with “30 sec/speed 5” previews a 30-second mixing step. A normal baking instruction stays text. Cups and spoons stay with the ingredient name. New drafts use en-US. Updating an existing recipe retains its stored locale. Source text is imported in its original language. The planner is read-only.

## 4. What you get
- **Device "Monsieur Cuisine Smart"** with:
  - **Live cooking status** (MC Smart): cooking state, operating mode, target
    temperature, speed, remaining time, recipe (name/image/ID) and step number,
    plus the binary sensors **Pre-heating** and **Scale active**. While the device
    is off, the live sensors read "unavailable".
    *(Actual temperature, lid and error code are **not** available via the cloud on
    the MC3.0 – see [How it works](HOW-IT-WORKS.md).)*
  - Diagnostic **Cloud connection** (connected/disconnected).
  - Sensor **Own recipes** (count).
- **Shopping list** as a to-do list and **Weekly planner** as a calendar from your
  account. Lines can be ticked off and free items deleted; the planner is
  read-only.
- **Action "Send recipe to Monsieur Cuisine"** (`monsieur_cuisine.send_recipe`):
  converts a recipe web page (schema.org, e.g. Chefkoch/Mealie) into a device
  recipe with machine steps.

## Troubleshooting
- **"Login failed":** The `code` is valid only briefly. Cancel the dialog and
  restart the sign-in.
- **Dialog stays on "Open website":** The browser helper is not installed or not
  active – without it the code doesn't arrive.
- **"Connection failed":** Network/cloud not reachable right now – try again later.
- **Cloud connection shows disconnected while cooking updates arrive.** Compare the time of the last device update with the cloud device-list reading. The two sources update independently.

## Privacy
- **No credentials** are stored – only the cloud session tokens (in the HA entry).
  Each user uses their **own account**. The captcha is never bypassed.

## Preview a recipe from the iPhone share sheet

On iOS 17 or later, open Shortcuts and create a shortcut that accepts **URLs** from the share sheet. Add a **Dictionary** with the text key `url` set to the shared URL and the Boolean key `dry_run` set to true. In the Home Assistant **Perform action** step, select your server, choose `monsieur_cuisine.send_recipe`, and use that dictionary for the action data. If several Monsieur Cuisine accounts are loaded, add the chosen account's `config_entry_id`. Use **Show Result** to read the returned preview and warnings. Sharing a recipe this way leaves it available for review before you decide to save a draft. [HA Companion shortcut setup](https://companion.home-assistant.io/docs/integrations/siri-shortcuts/)
