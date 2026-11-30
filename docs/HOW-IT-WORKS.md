# How it works

🌐 **English** · [Deutsch](FUNKTIONSWEISE.md)

> **Unofficial.** Not affiliated with Lidl, SilverCrest or Tecpal. The integration
> uses the undocumented cloud interface of the Monsieur Cuisine app. It **reads**
> status and account data and **writes recipes only into your own account** – it
> sends **no** control commands to the device.

This page describes how the integration works. For setup see
[`SETUP.md`](SETUP.md), for version differences
[`../CHANGELOG.md`](../CHANGELOG.md).

## Model coverage

Of the four Monsieur Cuisine models, only two report a live status over the
cloud; only those are interpreted here.

| Model | Name | Live status | Status format |
|---|---|---|---|
| **MC3.0** | MC Smart | ✅ tested | structured JSON (`extraInfo`) |
| **MC0.5** | MC Compact | ✅ format decoded, untested | binary TLV frame + `extraInfo` |
| MC2.0 | MC Connect | – not networked | — |
| MC1.1 | MC Plus | – not networked | — |

The device is assigned to one of the two classes (Compact or Smart) by its
**device identifier**; the Smart is the default case. A shared parser covers both
classes with two branches.

## Live status while cooking

The live status does **not** come via ordinary HTTP polls, but over a **gRPC
stream** from the vendor cloud. The integration subscribes to this stream (push)
and keeps it open; every state change produces a message. There is no poll
interval. If the stream drops (at the latest when the device switches off after
cooking), it reconnects with growing back-off and fetches a fresh session token
beforehand.

Each message contains:

- **`extraInfo`** – a JSON object with the prepared status (cooking state,
  operating mode, target temperature, speed, remaining time, step, etc.). This is
  the authoritative source on the **MC3.0**.
- **`hexCommand`** – on the **MC0.5** additionally a binary frame (TLV) carrying,
  among other things, the actual temperature and lid state. On the **MC3.0** this
  frame is a pure **command echo** (setpoints: target temperature, speed,
  remaining time, operating mode, counter, checksum) – it carries **no measured
  values** and is not evaluated by the vendor app either. On the MC3.0 the
  authoritative source is `extraInfo`.

Values are merged from both sources and mapped onto the entities. If a single
value is missing, that entity shows "unknown"; if the whole live status is
missing (device off), it counts as "unavailable".

**Model differences worth knowing:**

- The field names in `extraInfo` differ per model (e.g. temperature and speed).
  The integration knows both name sets.
- **On the MC3.0 the cloud transmits no measured values** – no actual
  temperature, lid, weight or error-code value (checked on the real device: while
  heating up no byte moves, `extraInfo` carries no such fields). Those entities
  therefore do not exist for the MC3.0. Only **states derived from measurements**
  are transmitted (e.g. "pre-heating").
- Times can arrive as remaining time (countdown) or as elapsed time (stopwatch);
  the mode is an attribute on the remaining-time sensor.

**Entities on the MC3.0:** cooking state, operating mode, target temperature,
speed, remaining time, recipe (name/image/ID as attributes) and step number in
recipe mode, plus the binary sensors **Pre-heating** and **Scale active**. The
done message (`DONE`/`RECIPE_DONE`) works as a trigger for notifications – not
`STEP_DONE` (that reports every intermediate step).

### Recipe step text and total

When a recipe is active, the integration loads the step text and the total number
of steps once (via the recipe API, `GET api/v2/recipes/{id}`) and caches it. The
step sensor then shows "Step N of M" with the step text as an attribute. The
total depends on the selected serving size.

## Shopping list and weekly planner

Both are read from the account at a calm interval (every 30 minutes):

- **Shopping list → to-do list.** Two sources in one list: the ingredients of the
  planned recipes and freely added entries. Quantities are taken over as **text**
  (they may contain fraction glyphs like ½/¼). Lines can be ticked off and free
  items deleted in Home Assistant; the weekly planner stays read-only.
- **Weekly planner → calendar.** Planned recipes appear as **all-day events** (the
  planner knows only days, no times), with the recipe name as the title and
  link/duration in the description.

## Sign-in

The user signs in with Lidl once (credentials and captcha stay between the user
and Lidl). From this login the integration obtains the vendor cloud's session
token and renews it on its own; a repeated Lidl login is not needed in normal
operation. The login runs through a small browser helper that captures the login
code and hands it to Home Assistant – see [`SETUP.md`](SETUP.md). The captcha is
never bypassed.

## Recipes

`monsieur_cuisine.send_recipe` converts a schema.org recipe page or Recipe JSON
into a personal recipe with machine steps. Preview it in Home Assistant, then
save it as a draft in your Lidl account. Add a picture and save the recipe
privately in the Monsieur Cuisine web editor.

`monsieur_cuisine.open_recipe_on_smart` asks a paired Smart to display an
existing catalogue recipe or a recipe saved as **Private** in the selected
account. Use the recipe ID from its detail page. Home Assistant needs an active connection to that
Smart. Confirm **Open** on the appliance to see the recipe overview. Home
Assistant shows the response in **Recipe request**. On the Cyprus Smart the private recipe opened with its title and cover, and HA received the matching acceptance.

## Cooking and account access

- Start cooking, change the temperature and operate the motor on the Smart.
  Home Assistant receives the cooking status over the cloud.
- It bypasses **no captcha** and stores no credentials in clear text in logs.
- It talks to **your own account only**, with gentle intervals.

## Limits / open

- Live values are tested on the **MC3.0**; the MC0.5 path is derived from the
  data format but not yet verified on a device.
- Actual temperature, lid, weight and error code on the MC3.0: **not available
  via the cloud** (checked on the real device, see above) – only locally on the
  device.
- Checking off the shopping list and deleting free items: active through the
  companion app's routes. Creating planner entries: not yet active.

### Smart capabilities by region

| Function | Cyprus, English | Germany, German |
| --- | --- | --- |
| Open a catalogue or private recipe | Tested on a paired MC Smart, including the cover of a private recipe. | Same HA action and German catalogue locale. A test on a German device is pending. |
| Read cooking progress | Turbo start and stop, a guided recipe step and scale activity observed on the Smart. | Decoder shared with CY. A simultaneous comparison with the German appliance and phone is pending. |
| Shopping list and weekly planner | Account data available in the HA to-do list and calendar. | German labels supported. Check the local day and completed items against the paired app for this account. |
| Dim the appliance display | Firmware 3090, appliance app V2.22.0 shows **Brightness**. **Modern / Classic** sets the manual cooking layout. A system-wide dark theme remains unverified. | Check the display settings on the installed firmware. |
| Voice control | The C1 manual describes asking for the remaining time and opening a cooking program through a linked Google Home account. Current regional availability is unverified. | The same manual describes these functions. Current regional availability is unverified. |

Start cooking from the appliance after opening a recipe. Opening the recipe, starting a cooking program and changing recipe steps are separate operations. The display and voice functions above refer to the appliance and its manufacturer integrations. [MC Smart C1 manual, display settings](https://manuals.sit-connect.com/public/articlemanual/ac8d0352-2f6c-49dc-80fa-4c7c69527033.pdf#page=23) · [Voice control, chapter 15](https://manuals.sit-connect.com/public/articlemanual/ac8d0352-2f6c-49dc-80fa-4c7c69527033.pdf#page=109)

### Favourites

The recipe search marks favourites when the account's bookmark list can be read. For a Cyprus account with favourites on the manufacturer website, this client received no list: the route of the website's favourites page answered HTTP 500 (HTTP 422 with the website's sort parameters), and the companion app's route answered HTTP 400 with code 90002 "Invalid request header". The search then reports favourites as unavailable and shows every other source. The Home Assistant log names the refused route.

### Account language and upstream issue 4

The Android companion APK 1.4.3 contains separate catalogue search, bookmark detail, account recipe and planner routes. APK strings identify candidate endpoints. A read of the public catalogue for the same query `langos` returned 21 results for en-US, 31 for de-DE and 12 for ro-RO on 30 November 2026. The Romanian result was “Langoși clasici”. Catalogue results alone cannot establish how an individual Romanian account stores its shopping list or plans.

For a read-only comparison in an installed account, an administrator can call the integration WebSocket command `monsieur_cuisine/recipes` with `action: language_check` and the config entry ID in `account`. This requests counts for the same account and local 30-day date range using three different Accept-Language headers. Login and configured region stay the same. A successful Romanian catalogue query does not certify Romanian sign-in. See [upstream report 4](https://github.com/MrVain74/ha-monsieur-cuisine/issues/4).

**Authenticated comparison on a Cyprus account.** With the account, login country and 30-day planner window held constant, own recipes, planner entries and recipes on the shopping list were returned with en-US only; de-DE and ro-RO returned none of them.

The comparison is read-only. It shows a language-dependent server response for these account records. The Romanian reporter can repeat the comparison with their own populated account and a date range containing a known plan. It remains unknown which locale holds their data. A recipe import failure selecting an unrelated boolean from the integration's state has a separate cause.
