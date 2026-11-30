# Changelog

All notable changes to this integration. Format based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Unofficial – not
affiliated with Lidl, SilverCrest or Tecpal.

## [Unreleased]
### Added
- **Cyprus (English) accounts.** Setup and **Reconfigure** offer Cyprus / English and Germany / German. Cyprus signs in with `country_code=CY` and `language=en-CY` and reads data with `en-US`; Germany keeps `de-DE`.
- The account locale is used for shopping lists, weekly plans, recipe details and imported drafts.
- English machine instructions and fractional ingredients are imported from schema.org pages and JSON.
- With several accounts loaded, the recipe destination is selected explicitly.
- **Open a recipe on the Smart.** Pair Home Assistant with a Smart by photographing its current QR code (or pasting the QR text) in the integration's **Configure** dialog; the scanner reads dense and off-centre codes and, in compatible browsers, live camera frames. `monsieur_cuisine.open_recipe_on_smart` requests a catalogue recipe or a privately saved one (resolved through its owner's account), checks the paired connection first and waits up to 5 min 30 s for **Open** or **Deny** on the appliance. A **Recipe request** sensor reports the answer.
- **Recipe panel** (Monsieur Cuisine in the sidebar): search your own recipes, the localized catalogue, community recipes and favourites; select a result and open it on the Smart; follow the kitchen status (current recipe, step and timer) in a compact bar. The shopping list and the weekly planner have their own views (`/mc-recipes/shopping`, `/mc-recipes/planner`).
- Shopping list view grouped by supermarket aisle or by recipe, with same-named ingredients added up, staples folded into "Probably at home" and bought items into "Done".
- Weekly planner view: today's dish with picture, ingredients and a start time for a chosen ready time (in Home Assistant's 12/24-hour format), the week as day cards and a summary of dishes, cooking time and items still to buy.
- **Recipe import review.** `monsieur_cuisine.send_recipe` and the panel preview a link or recipe JSON as machine steps before anything is saved. **Save privately with image** crops a cover photo and saves a new recipe twice, as the manufacturer editor does (the first save stays a draft). English and German category and difficulty identifiers of the respective catalogue are used; a missing preparation time is reported before any upload.
- Browning instructions with one time and one temperature become a **Roast** step; English recipes keep tablespoons, teaspoons, pinches and punnets as units; imported steps keep the step names of their source.
- Recipe guides for AI assistants (`skills/monsieur-cuisine-recipes`).
- Read-only `language_check` panel command that compares account counts across request languages (see HOW-IT-WORKS, issue 4).
- **Copy the shopping list into a to-do list.** `monsieur_cuisine.copy_shopping_list` (and a control on the panel's shopping view) copies the open lines with their totals into a to-do list that stores descriptions, for example Local To-do. Repeating it adds nothing twice; a line renamed or ticked off in the target list stays that way until its amount changes, then the copied line is updated. `dry_run` reports the plan without writing. Two copies into the same list run one after the other.
- **Edit the Monsieur Cuisine shopping list from Home Assistant** through the companion app's plain shopping list routes (Android app 1.4.3): ticking a line in the to-do entity or on the panel writes it back, free items can be deleted, and the panel removes a recipe from the list or clears the list after a second tap. Removing and clearing apply only to the account and the list as shown.

### Changed
- The sign-in confirmation in Home Assistant follows the language of the Lidl account, also when the browser prefers another language.
- Browser helper 0.3.0 requires a trusted Home Assistant origin. Reload the unpacked copy in Chrome after updating it.
- Favourites try the route of the manufacturer's favourites page first and the companion app route second; a refusal is logged and retried after ten minutes.
- When the manufacturer declines a Smart request, the log records its short reason next to the HTTP status and code, without pairing credentials or device identifiers.
- The panel files are served under a path with the integration version, so browsers load a new panel after an update.
- The supermarket aisles are assigned by the integration and shared by the panel and the copy. A copy merges same-named lines.

### Fixed
- Local calendar dates stay correct at midnight and across daylight-saving transitions.
- A refused JWT refresh (HTTP 400, 401 or 403) now starts reauthentication; a server outage during the refresh is reported as a temporary error instead.
- The sign-in callback compares its one-time token in constant time.
- Recipe links reach only public websites: addresses in the home network are refused, also after a redirect (at most three, each checked) and in the connection's own name resolution. Pages are capped at 4 MB and 300 ingredient or step lines and parsed outside the event loop.
- The recipe search reads at most ten pages of own recipes, the planner calendar at most 400 days per request. A failed setup stops the live connection again. Panel and import errors are translated.

## [0.4.13] – 2026-10-14
### Added
- **Debug dump of the raw live frame.** With debug logging enabled, every live
  message is logged once as `MC-Live Rohframe: model=… extraInfo=… hexCommand=…`,
  **before** the model gate. This lets testers with other models
  (MC Compact/Connect/Plus) capture their raw data for decoding without owning a
  packet sniffer. Debug-level only; may contain device ID / recipe data, so
  anonymize before sharing.

## [0.4.12] – 2026-10-14
### Changed
- **Notification blueprint now alerts only on device-initiated events** – a step
  that ran out on its own, the whole process finishing, or the target temperature
  being reached. Step changes/cancels *you* trigger no longer notify (you're
  standing at the device anyway); detected via the previous state
  (`from_state == 'running'`). Adds a "target temperature reached" message and
  fixes a stray "None" when a step has no text. Verified against the real device.
  (Built by Code, integrated here.)

### Docs
- **Repo moved to English** for its public face: README wording, issue templates
  and the Changelog headings. The integration's in-app texts are now **English by
  default** (`strings.json`); **German ships as a translation** (`translations/de.json`).
- No core functionality change; 172 tests green.

## [0.4.11] – 2026-10-14
### Presentation
- **Eigenes Icon** (`custom_components/monsieur_cuisine/brand/icon.png` +
  `icon@2x.png`, eigenes Design, kein Hersteller-Logo) – erscheint in HACS und
  deckt zugleich den HACS-brands-Rückfallpfad ab.
- **README** mit Logo, Badges (Tests, hassfest, HACS, Release, Lizenz) und
  **„In HACS öffnen"-Button** (My-Home-Assistant, 1-Klick-Repo).
- **Issue-Vorlagen** (Fehler/Wunsch) mit Hinweis „keine Zugangsdaten/Tokens/
  Geräte-IDs posten".
- **Workflows aufgeteilt** in `tests`, `hassfest`, `hacs` – damit jeder Check
  ein eigenes (grünes) Badge hat.
- Keine Funktionsänderung; 172 Tests grün.

## [0.4.10] – 2026-10-14
### Fixed – getting CI/validation green
- **hassfest:** Übersetzungstexte dürfen **keine URLs** enthalten. Der
  Browser-Helfer-Link im Schritt `user` steht jetzt als Platzhalter
  `{helper_link}` in `strings.json`/`translations` und wird im Config-Flow über
  `description_placeholders` gefüllt (Link bleibt klickbar).
- **hassfest-Warnung** behoben: `CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)`
  in `__init__.py` (Integration hat keine YAML-Konfiguration).
- **Test-Workflow:** installiert jetzt `aiohttp` (für den Koordinator-Test
  nötig; vorher nur `pytest`).

### Note
- **HACS-Validierung** bleibt rot, bis die GitHub-**Topics** gesetzt sind und ein
  **brands**-Icon vorliegt (`brand/icon.png` oder PR an `home-assistant/brands`).
  Vermerkt in `hacs-default-checkliste.md`. Keine Funktionsänderung; **172 Tests** grün.

## [0.4.9] – 2026-10-14
### Added
- **Schritt-Text und Gesamtzahl.** Der Schritt-Sensor zeigt weiterhin die
  Nummer als Zustand, bekommt aber Attribute dazu: `text`, `schritte_gesamt`,
  `titel` und `schritt_modus`. Damit lässt sich „Schritt 8 von 8: Dampfgaren"
  anzeigen, ohne am Gerät zu stehen.
- `McClient.get_recipe(id)` holt das Rezept über **`api/v2/recipes/{id}`**.
  Der v1-Pfad liefert `servingSizes` nur mit `amount` und `id`, also ohne
  Schritte – im APK ist `UrlConstant.Recipe.RECIPES_ID` zwar auf v1 deklariert,
  wird dort aber nirgends benutzt (toter Code, der in die Irre führt).
- Der Live-Coordinator lädt das Rezept **einmal bei Rezeptwechsel** nachträglich
  und hält es im Speicher – nicht pro Frame, der Strom pusht im Sekundentakt.
  Scheitert der Abruf, bleibt es bei der blanken Schrittnummer.
- Neu: `mcbridge/steps.py` mit der reinen Auswahllogik (kein Netz, kein HA).

### Wichtig dabei – drei Stolperfallen, am echten Rezept geprüft
- **Die Gesamtzahl hängt an der Portionsgröße.** Bei „Kartoffeln kochen"
  (ID 57325) hat die 6-Portionen-Größe **7** Schritte, die anderen **8**. Blind
  `servingSizes[0]` zu nehmen zeigt irgendwann „Schritt 7 von 8". Gewählt wird
  daher nach `currentServingSizeId` aus dem Strom, sonst
  `defaultServingSizeId`, sonst die erste.
- `currentServingSizeId` passt auf `servingSizes[].id` (kleine Ordnungszahlen
  1, 2, 3) – **nicht** auf `amount` (4, 2, 6).
- `description` kann **leer** sein; dann trägt `name` den Text (Schritt
  „Dampfgaren"). Die Anzeige fällt entsprechend zurück.
- `stepIndex` aus dem Strom ist **1-basiert** und bildet direkt auf `step` ab
  (am Gerät geprüft: Dampfgar-Schritt meldete 8, `step` war 8). Rückfälle über
  `order` und die Listenposition sind eingebaut.

### Nicht übernommen
- `deviceSetting` aus dem Rezept wird **nicht** als Zustand ausgegeben, nur
  `mode` als Attribut. Es ist kein verlässliches Abbild: Beim Dampfgar-Schritt
  steht dort `temperature: 0` und `speed: null`, während das Gerät 120 °C und
  Stufe 1 fuhr. Nur `time: 900` stimmte. Ist-Werte kommen weiter aus dem Strom.

### Tests
- Neu: `tests/test_steps.py` mit 26 Fällen – Portionsgrößen-Auswahl samt
  Rückfällen, unterschiedliche Schrittzahlen je Größe, leeres `description`,
  1-basierte Zuordnung und die Attribute für den Sensor. Der Prüfstand bildet
  die Eigenheiten des echten Rezepts nach; die Logik wurde zusätzlich gegen die
  echte API-Antwort gegengeprüft. Gesamt **172 Tests**.

## [0.4.8] – 2026-10-13
### Fixed
- **„verstrichen"-Attribut der Restzeit.** Beim Countdown zeigte es die Restzeit
  statt der verstrichenen Zeit. Jetzt wird es aus **Gesamt − Rest** abgeleitet,
  wenn der Dienst keine verstrichene Zeit mitschickt (MC3.0 und MC0.5).

### Changed
- **Diagnose-Logzeilen (`MC-…`) auf `debug` gesenkt**, soweit sie Routine sind
  (Callback-Ablauf, „Einloesung erfolgreich"). Echte Fehler bleiben `warning`.
  Das Log ist im Normalbetrieb damit ruhig.

### HACS preparation
- **`hacs.json`** im Repo-Root (Anzeigename, README-Anzeige).
- **GitHub-Workflows** `.github/workflows/`: HACS-Action + hassfest (Validierung)
  und eine Test-CI (pytest).

### Added
- **Blueprint** `blueprints/automation/monsieur_cuisine/koch_benachrichtigung.yaml`:
  Push-Mitteilung bei fertigem Schritt (`step_done`) und/oder fertigem Rezept/
  Vorgang (`done`/`recipe_done`), Ziel-Dienst und Umfang wählbar.

### Tests
- `tests/test_status_frame.py` + `tests/test_live_status.py`: „verstrichen"-
  Ableitung für TLV und MC3.0. Gesamt **146 Tests**.

## [0.4.7] – 2026-10-13
### Docs
- **README und `FUNKTIONSWEISE.md` an die v0.4.6-Entitäten angepasst.** Die
  Beschreibungen nannten noch die entfernten Entitäten (Ist-Temperatur, Deckel,
  Fehlercode) und keine der neuen.
  - README: Status v0.4.7; „Live cooking status" und die Entitätenliste neu
    (Kochzustand, Betriebsart, Ziel-Temperatur, Stufe, Restzeit, Rezept, Schritt;
    Binärsensoren Vorheizen/Waage/Cloud-Verbindung). Hinweis ergänzt, dass der
    MC3.0 ein Befehls-Echo schickt – keine Messwerte (Ist-Temp/Deckel/Fehlercode).
  - `FUNKTIONSWEISE.md`: `hexCommand` beim MC3.0 als Befehls-Echo beschrieben;
    Modellunterschiede und Grenzen auf „Messwerte über die Cloud nicht verfügbar"
    aktualisiert; neue Entitätenliste und der `DONE`/`RECIPE_DONE`-Hinweis für
    Benachrichtigungen; Schritttext/Gesamtzahl als offener Punkt.
- Keine Code-Änderung; **145 Tests** unverändert grün.

## [0.4.6] – 2026-10-13
### Removed – values the cloud doesn't expose
Am Testabend mit dem echten Gerät gemessen (vier Mitschnitte, 150 Frames):
- **Ist-Temperatur**: 2 Minuten Heizen von kalt auf 100 °C – kein Byte wandert
  mit, kein Feld in `extraInfo`. Auch der Griff „Ziel 130 → 65 °C bei kochendem
  Topf" (Heizung zwangsweise aus) änderte nichts.
- **Deckel**: nicht übertragen. Selbst PAUSE und STOP stehen nicht im Rahmen.
- **Fehlercode**: „Topf zu heiß" stand auf dem Display, das Gerät kochte weiter,
  `commandType` blieb `RUNNING` – kein Feld, kein Byte.

Die drei Entitäten standen dauerhaft auf „unbekannt" und sind raus.

### Added
- **Betriebsart** (`sensor`): aus **Byte 19** des Rahmens, das der
  Geräte-Nummerierung folgt (`DeviceConstants.CookModeConstants`). Live belegt:
  1 manuell, 3 dämpfen, 5 kneten. Hier ist der Rahmen die **bessere** Quelle –
  beim Kneten schickte der Dienst `extraInfo.cookMode = 124`, einen Wert ohne
  Tabelle, während Byte 19 klar „kneten" sagte. Bei Rezepten wechselt die
  Betriebsart pro Schritt.
- **Rezept** (`sensor`): Name des laufenden Rezepts, mit Rezept-ID, Bild-URL und
  Portionsgröße als Attribute. Diese Felder schickt der Dienst nur im
  Rezeptbetrieb (`type == 1`).
- **Schritt** (`sensor`): Nummer des laufenden Rezeptschritts.
- **Vorheizen** (`binary_sensor`): aus `isPreHeat`. Der Wechsel von an auf aus
  **ist** das Signal „Zieltemperatur erreicht" – erst danach läuft der
  Schritt-Timer. Es gibt nur im Rezeptbetrieb eine Vorheizphase.
- **Waage** (`binary_sensor`): `cookMode == 17`. Das Gewicht überträgt der
  Dienst nicht, nur die Tatsache, dass gewogen wird.
- **Drehrichtung** als Attribut der Betriebsart, aus Byte 17 (im Knetprogramm
  wechselt es – Deutung als Linkslauf noch zu bestätigen).

### Notee für Automatisierungen
- Fertig-Meldung: auf `done` oder `recipe_done` hören, **nicht** auf
  `step_done` – sonst meldet es jeden Zwischenschritt. Beobachtet wurden
  `PREPARE`, `START`, `RUNNING`, `PAUSE`, `RESUME`, `STOP`, `DONE`,
  `STEP_DONE`, `STEP_STOP`, `RECIPE_DONE`.
- Zustandswechsel kommen in 1–2 s als Ereignis, dazwischen alle 10 s ein
  Herzschlag. Nach `DONE` endet der Strom.
- „Vorheizen" bleibt bei Zielen über dem Siedepunkt dauerhaft an (Dampfgaren
  mit 120 °C: der Fühler sieht nie mehr als 100 °C). Das ist korrekt.
- Im Knetprogramm schwankt die Stufe im Intervall zwischen 0 und 4.

### Tests
- 19 neue Fälle: Betriebsart aus Byte 19 (inkl. unbekannter Wert), Drehrichtung,
  der gemessene Knetschritt, Rezeptfelder, manueller Betrieb ohne Rezeptfelder,
  alle beobachteten Zustände, und dass Byte 19 den unbrauchbaren
  `cookMode = 124` schlägt. Gesamt **145 Tests**.

## [0.4.5] – 2026-10-13
### Fixed
- **Live-Status erholt sich nach langer Geräte-Pause von allein.** Beim
  Live-Test am 13.10. standen die Sensoren still: Werte eingefroren seit Stunden,
  Cloud-Verbindung „off", und erst ein Neuladen der Integration brachte sie
  zurück. Ursache war **nicht** das Gerät (es war tagelang aus und wurde erst zum
  Test eingeschaltet), sondern der Live-Strom:
  * **Kein Keepalive am gRPC-Kanal.** Liegt der Strom lange still (Gerät aus),
    kann die TCP-Verbindung unbemerkt sterben (NAT-/Idle-Timeout). Der Client
    merkte das nie – `async for` hing für immer, der Reconnect lief nie wieder an.
    Jetzt sendet der Kanal Keepalive-Pings; eine tote Verbindung fällt als Fehler
    auf und wird neu aufgebaut.
  * **Reconnect holte keinen frischen JWT.** `token()` erneuerte nur, wenn der
    Token fehlt, nicht wenn er abgelaufen ist – ein Neuaufbau wäre mit totem
    Token ins Leere gelaufen. Vor jedem Neuaufbau wird jetzt ein frischer Token
    erzwungen (der allererste Verbindungsaufbau nutzt den gespeicherten weiter).
  * **Watchdog.** Kommt über `LIVE_WATCHDOG` (15 min) keine Meldung, wird der
    Strom mit frischem Token neu aufgebaut – Sicherheitsnetz zusätzlich zum
    Keepalive. Ein sauberes Strom-Ende zieht die Wartezeit nicht hoch; nur echte
    Fehler laufen in die wachsende Backoff-Zeit.

### Tests
- Neu: `tests/test_live_reconnect.py` – Keepalive-Optionen am Kanal, Watchdog
  baut neu auf und erzwingt dabei einen frischen Token, normale Meldung wird
  verarbeitet. Gesamt **126 Tests**.

## [0.4.4] – 2026-10-13
### Added
- **Erneute Anmeldung (Reauth) ohne Löschen.** Wird die gespeicherte Sitzung
  ungültig (z. B. Passwortwechsel bei Lidl oder längere Pause), wirft der Abruf
  `ConfigEntryAuthFailed` – HA bietet jetzt einen **„Erneut anmelden"**-Knopf.
  Der Flow (`async_step_reauth` → `reauth_confirm` → Browser-Helfer-Login)
  **frischt den bestehenden Eintrag auf** statt einen zweiten anzulegen; Gerät
  und Einstellungen bleiben. Meldet sich ein **anderes** Konto an, bricht er mit
  `reauth_account_mismatch` ab. Neue Texte in `strings.json` + de/en.
- **Config-Entry-Migration (`async_migrate_entry`).** Hebt einen Eintrag beim
  Versionssprung aufs aktuelle Format, **ohne neue Anmeldung** – die Tokens
  bleiben erhalten, nur Felder ziehen um. Erster Schritt v1 → v2: `refresh_token`
  → `lidl_refresh_token`. Die reine Umzugslogik steht HA-frei in `migration.py`
  (`migrate_data`); ein Downgrade (Eintrag neuer als der Code) wird abgelehnt.

### Background
- Damit ist beantwortet, was bis dahin ungetestet war: **Ein Update der
  Integration erzwingt keine neue Anmeldung.** Die Anmeldung liegt im
  Config-Eintrag (`.storage`), den ein HACS-Update nicht anfasst; der JWT wird
  ohnehin automatisch erneuert. Die beiden neuen Bausteine sichern die zwei
  Restfälle ab: Format-Änderung (Migration) und serverseitig entzogene Sitzung
  (Reauth).

### Rule
- `McConfigFlow.VERSION` nie anheben, ohne in `migration.migrate_data` einen
  Umzug **und** einen Test zu ergänzen. Ein Test wacht darüber, dass
  `VERSION == migration.CURRENT_VERSION`.

### Tests
- Neu: `tests/test_migration.py` (v1→v2-Umzug, keine Seiteneffekte, Versions-
  Gleichheit) und `tests/test_reauth.py` (Hinweis zuerst, External Step,
  Eintrag-Auffrischung + reload, Konto-Mismatch). Gesamt **123 Tests**.

## [0.4.3] – 2026-10-13
### Docs
- **Nutzer-Doku von erledigten Entwicklungsthemen bereinigt.** In `README.md`,
  `docs/EINRICHTUNG.md` und `docs/FUNKTIONSWEISE.md` standen noch Hinweise auf
  inzwischen gelöste Probleme und entfernte Anmeldewege. Wer über HACS neu
  installiert, bekommt immer die aktuelle Version; solche Versions-Notizen
  gehören in diesen Änderungsverlauf, nicht in die Anleitung.
  - `EINRICHTUNG.md`: die beiden historischen Login-Fehler (Dialog-Hänger bis
    v0.3.2/0.3.3, Doppel-Einlösung `invalid_grant` v0.3.3) aus „Problemlösung"
    entfernt – die vier aktuellen Symptom-Punkte bleiben. „In Arbeit: Live-Status"
    entfernt (ist deployt). „Was du bekommst" um **Live-Status** (Kochzustand,
    Temperaturen, Stufe, Restzeit, Fehlercode, Deckel), **Einkaufsliste** (To-do)
    und **Wochenplaner** (Kalender) ergänzt. Verweis auf die bis 0.3.9 entfernten
    Anmeldewege gestrichen.
  - `README.md`: Status auf v0.4.3; Satz über die in 0.4.0 entfernten Wege
    (Lesezeichen/manuell) gestrichen – die Begründung für den einen Weg bleibt.
  - `FUNKTIONSWEISE.md`: „Drei Anmeldewege" → der eine Weg über den Browser-Helfer.
- Keine Code-Änderung; **114 Tests** unverändert grün.

## [0.4.2] – 2026-10-13
### Fixed
- **Die Lidl-Anmeldung öffnete sich beim Hinzufügen sofort**, ohne Vorab-Hinweis
  (Folge des Umbaus in 0.4.0: `async_step_user` gab direkt den External Step
  zurück). Wer nicht wusste, dass dafür der Browser-Helfer laufen muss, stand
  vor einer Lidl-Seite, die nichts zurückmeldet.

  Jetzt kommt zuerst ein **einzelner Hinweis-Schritt** ohne Eingabefeld:
  „Browser-Helfer bereit?" samt Installationslink. Erst nach **Absenden** folgt
  der External Step mit der Lidl-Anmeldung. Kein Menü – nur dieser eine Hinweis.

### Changed
- Der External Step heißt jetzt `login` (`async_step_login`), der Hinweis bleibt
  `user`. Die Empfangs-Adresse findet den Schritt über die `step_id`, also ohne
  Änderung am Callback.
- Texte für beide Schritte in `strings.json` und den Übersetzungen (de + en);
  der Installationslink des Helfers sitzt jetzt im Hinweis-Schritt, wo er vor
  der Anmeldung gelesen wird.

### Unchanged
- Die Doppel-Treiber-Logik aus 0.4.1 (`DATA_FLOW_FINISHING`, `_redeem_once`,
  Vortritt für den Dialog, `already_configured` als Erfolg) und die
  Empfangs-Adresse selbst: nicht angetastet.

### Tests
- Neu in `tests/test_redeem_once.py`: der erste Aufruf muss ein **Formular**
  liefern und dabei weder einen `state` anlegen noch eine Adresse öffnen; nach
  dem Absenden kommt der External Step mit `step_id="login"`; der Code läuft
  über `async_step_login` herein. Gegen 0.4.1 scheitern sie mit
  `assert 'external' == 'form'`. Gesamt **114 Tests**.

## [0.4.1] – 2026-10-13
### Fixed
- **Ersteinrichtung zeigte zwei Fehlerdialoge, obwohl sie klappte.** Der Eintrag
  wurde angelegt, danach erschienen „Invalid flow specified" auf der
  Integrationsseite und „Anmeldung nicht abgeschlossen (already_configured)" auf
  der Callback-Seite.

  Ursache war **nicht**, dass die „ein Treiber"-Logik gefehlt hätte – sie war da,
  aber ihr Signal war unzuverlässig. Die Empfangs-Adresse fragte „steht der Flow
  noch in HAs `async_progress`?". HA entfernt ihn dort aber erst, **nachdem** der
  Eintrag angelegt **und eingerichtet** ist (erster Coordinator-Abruf übers Netz
  inklusive). Das dauert länger als die zwei Sekunden Vortritt – die
  Empfangs-Adresse hielt den Dialog für untätig und lief ein zweites Mal los.
  Der zweite Durchlauf brach mit `already_configured` ab (Fehlerseite) und
  entfernte dabei den Flow, worauf der noch laufende Aufruf der Oberfläche in
  `UnknownFlow` lief („Invalid flow specified").

  Zwei Änderungen:
  * `async_step_finish` **beansprucht** den Abschluss jetzt synchron beim
    Betreten (`DATA_FLOW_FINISHING` in `hass.data`). Die Empfangs-Adresse wartet
    auf diese Markierung statt auf `async_progress` und hält sich heraus, sobald
    der Dialog angetreten ist – im Normalfall nach Millisekunden.
  * `already_configured` gilt auf der Callback-Seite als **Erfolg**, nicht als
    Fehler. Es bedeutet genau das: jemand anderes war schneller. Echte Abbrüche
    (`invalid_auth`, `cannot_connect`) bleiben Fehler.
- `McConfigFlow.async_remove()` räumt Token und Beanspruchung auf, wenn HA den
  Flow verwirft – etwa wenn der Nutzer den Dialog abbricht.

### Tests
- `tests/test_callback_flow.py`: vier neue Fälle, darunter die Reproduktion
  (Dialog hat beansprucht, Flow steht aber noch in `async_progress` → kein
  zweiter Aufruf, keine Fehlerseite) und die Beanspruchung mitten in der
  Vortrittszeit. Gegen v0.4.0 scheitern sie mit `assert 400 == 200`.
- `tests/test_redeem_once.py`: Doppel-Aufruf von `finish` ergibt **genau einen**
  Eintrag (Unique-ID-Schutz von HA im Testdoppel nachgebildet), die
  Beanspruchung wird gesetzt, `async_remove` räumt auf. Gesamt **111 Tests**.

### Known limitation
- Träte die Oberfläche erst **nach** Ablauf der Vortrittszeit an (also später als
  zwei Sekunden), könnte sie weiterhin als Zweite in den Abschluss laufen und
  einen Hinweis zeigen. Im Normalfall meldet sie sich nach Millisekunden; diese
  Lücke lässt sich ohne Eingriff in HAs Flow-Verwaltung nicht ganz schließen.

## [0.4.0] – 2026-10-13
### Changed – user-facing
- **Nur noch ein Anmeldeweg: der Browser-Helfer.** Das Auswahlmenü beim
  Hinzufügen ist weg; die Einrichtung geht direkt in den Login. Die Wege
  „Ohne Zusatzprogramm (Lesezeichen)" und „Manuell (Quelltext einfügen)" sind
  **vollständig entfernt** – sie waren in Chrome nicht zuverlässig: die
  Weiterleitung auf die App-Adresse wird dort stillschweigend verworfen, und die
  `form_post`-Seite mit dem Code ist flüchtig (Chrome unterbricht sie mit der
  „nicht sicher"-Warnung).
- `async_step_user` ist jetzt der Login-Schritt selbst (vorher `async_step_auto`
  hinter einem Menü). Wer die Integration erneut hinzufügt, landet sofort im
  gewohnten „Website öffnen".

### Removed
- Flow-Schritte `async_step_bookmark` und `async_step_manual`.
- `McLoginView` samt Lesezeichen-Hilfsseite, `LOGIN_PATH`, Eingabefeld
  `redirect_url`.
- In `mcbridge/auth.py`: der Parameter `response_mode` von `authorize_url`
  (Weg A braucht den Query-Modus, und der ist die Vorgabe) sowie `extract_code`
  und `code_from_redirect` – beide gab es nur für die entfernten Wege.
- Alle zugehörigen Texte in `strings.json` und den Übersetzungen (de + en),
  einschließlich des nun gegenstandslosen `error`-Blocks.

### Unchanged
- `McCallbackView` und `ensure_views` bleiben – Weg A braucht die
  Empfangs-Adresse, und sie muss schon während des Dialogs registriert sein.
- Einmal-Einlösung (`_redeem_once`), Vortritt für den offenen Dialog,
  Live-Status, Einkaufsliste und Wochenplaner: nicht angetastet.

### Tests
- `tests/test_auth_code.py` → `tests/test_authorize_url.py`, neu geschrieben für
  den einen Weg (Rückleit-Adresse, state, PKCE, Pflichtparameter, kein
  `response_mode`). `tests/test_redeem_once.py` prüft jetzt `async_step_user`.
  Gesamt **105 Tests**.

### Doku
- README und `docs/EINRICHTUNG.md` beschreiben nur noch den Helfer-Weg, mit der
  Begründung, warum ein Zusatzprogramm nötig ist.

## [0.3.9] – 2026-10-13
### Docs
- README aktualisiert: Live-Status-Sensoren sowie Einkaufsliste/Wochenplaner
  sind **erledigt** (vorher „geplant"); Entitätenliste und Tabelle der
  unterstützten Modelle ergänzt; Hinweis, dass die Integration nur liest und
  keine Steuerbefehle sendet.
- Neu: `docs/FUNKTIONSWEISE.md` – wie die Integration arbeitet (Modell-Abdeckung,
  Live-Status über gRPC, Einkaufsliste/Kalender, Anmeldung, Rezepte, Grenzen),
  ohne interne Details des dekompilierten App-Codes.

## [0.3.8] – 2026-10-13
### Fixed
- **`extraInfo` wurde beim MC3.0 nicht ausgewertet.** Seit 0.3.5 las
  `decode_extra_info` die Feldnamen des **MC0.5** (`temperatureValue`,
  `speedLevel`). Der MC3.0 benutzt laut App-Quellcode aber `ExtraInfoEntity`
  mit `temperature` und `speed` – beide Werte blieben deshalb leer. Jetzt
  greifen **beide** Namenssätze; `-1` gilt als „nicht vorhanden".
- **Stufe aus `extraInfo` wird nicht mehr halbiert.** Die App gibt sie
  unverändert an die Anzeige weiter (`fe/b.java`, `fe/c.java`); nur der Rohwert
  aus dem Hex-Rahmen ist ein Doppelwert. Die Halbierung bleibt dort.
- `extraInfo` mit `command != 1` wird vermerkt (die App wertet nur `1` aus),
  aber nicht verworfen.

### Docs
- Modell-Abdeckung aus dem APK geklärt: **MC3.0** (Smart) und **MC0.5**
  (Compact) sind IoT-/live-fähig, **MC2.0** und **MC1.1** nicht. Die App
  klassifiziert über die **Geräte-ID** (`MC30` ist die Vorgabe). Ein Parser mit
  zwei Zweigen deckt beide Formate ab – genau so ist `status.py` gebaut.
- Negativbefund: die App enthält **keinen** Bild-Upload und **kein** Anlegen
  von Rezepten – dieser Weg liegt in der Website-API, nicht im APK.
- Der Steuerbefehl-Katalog (`iot/v1/sendCommand`) ist als reine Referenz
  festgehalten; diese Integration sendet nichts davon.
- Die ausführlichen Befunde liegen in den (privaten) Projektunterlagen; eine
  bereinigte öffentliche Fassung folgt erst nach Freigabe.

### Security
- Georgs echte `user_id` durch einen Dummy ersetzt (`tools/grpc_status.py`
  sowie `tests/test_live_status.py`). **Hinweis:** in der bereits
  veröffentlichten Historie (Commit `31c1f1f`) steht sie noch.

### Tests
- `tests/test_live_status.py` um die MC3.0-Feldnamen erweitert (eigener
  Namenssatz, `-1` als „fehlt", fehlende Ist-Temperatur und Fehlercode,
  `command`-Vermerk). Gesamt **114 Tests**.

## [0.3.7] – 2026-10-13
### Changed
- Einkaufsliste und Wochenplaner hängen jetzt am Monsieur-Cuisine-Gerät statt
  frei zu stehen. Dadurch heißen sie eindeutig „Monsieur Cuisine Einkaufsliste"
  bzw. „… Wochenplaner" (vorher bloß „Einkaufsliste"/„Wochenplaner", was mit
  anderen Listen kollidierte) und erscheinen auf der Gerätekarte.

## [0.3.6] – 2026-10-13
### Added
- **Einkaufsliste als Aufgabenliste (`todo`).** Zeigt die Konto-Einkaufsliste in
  Home Assistant – Rezept-Zutaten und freie Einträge in einer Liste, mit Menge
  und Einheit als Text (Unicode-Brüche ½/¼ bleiben erhalten), inklusive
  abgehakt/offen. Vorerst **nur lesend**; das Abhaken im HA folgt, sobald der
  Schreib-Endpunkt am echten Konto bestätigt ist.
- **Wochenplaner als Kalender (`calendar`).** Geplante Rezepte erscheinen als
  **Ganztagstermine** (der Planer kennt nur Tagesfächer; `date` statt `datetime`,
  sonst verschiebt die Zeitzone den Eintrag auf den Vortag). Rezeptname als Titel,
  URL und Dauer in der Beschreibung. Beliebige Zeiträume werden in
  ≤1-Monats-Scheiben geholt (API-Grenze).
- `McAccountCoordinator`: ruhiger Abruf (30 min) von Einkaufsliste und
  Planer-Vorschaufenster; ein Planer-Fehler reißt die Einkaufsliste nicht mit.

## [0.3.5] – 2026-10-13
### Added
- **Live-Status beim Kochen (Push über gRPC).** `McLiveCoordinator` abonniert
  `loginDeviceStatus` auf `mc-grpc.tecpal.com`, hält den Strom offen, verbindet
  mit wachsender Wartezeit neu (5 s → 5 min) und holt den JWT vor jedem Versuch
  frisch. Kein Abrufintervall – jede Meldung wird durchgeschoben. Nur Geräte des
  Modells **MC3.0** werden gedeutet; andere Modelle werden einmal gemeldet und
  übersprungen.
- **Neue Entitäten** am bekannten Gerät: Kochzustand, Ist-Temperatur,
  Ziel-Temperatur, Stufe, Restzeit (mit `zeitmodus` countdown/stoppuhr sowie
  Gesamt- und verstrichener Zeit als Attribute), Fehlercode (Diagnose) und
  Deckel (Binärsensor).
- `mcbridge/status.proto` liegt jetzt in der Integration; `grpcio` ist als
  Anforderung im Manifest eingetragen.

### Changed
- `mcbridge/status.py` versteht jetzt **beide** Statusformen: den TLV-Rahmen der
  MC05-Kette (unverändert) **und** den festen MC3.0-Rahmen aus dem Live-Strom,
  dazu `extraInfo` als strukturierte und bevorzugte Quelle. `decode_status`
  entscheidet anhand des Inhalts, verschmilzt beide Quellen und **wirft nie** –
  was schieflief, steht in `problems`, woher ein Wert kommt, in `sources`.
- Erkenntnis aus dem APK: Die Ziel-Temperatur des MC3.0 ist ein **Index**
  (0 = aus, 1 = 37 °C, ab 2 in Fünferschritten von 40 °C) – damit erklärt sich
  der Sonderfall 37 °C. Zeiten stehen in `extraInfo` in **Millisekunden**, im
  TLV-Rahmen in Sekunden.

### Open (to confirm with a live capture)
- Startkennung des MC3.0-Rahmens (`AA 00 …` statt `5A A5`) und ob die Stufe
  wirklich halbiert werden muss – der Rohwert steht als Attribut `rohwert` am
  Stufen-Sensor.
- Der Deckel kommt bisher nur aus dem TLV-Rahmen (Tag 0x0209); in `extraInfo`
  fehlt er, der Offset im MC3.0-Rahmen ist noch unbekannt. Bis dahin bleibt der
  Binärsensor unbestimmt.

### Tests
- Neu: `tests/test_live_status.py` – protobuf-Codec (gegen die offizielle
  Serialisierung geprüft: byte-identisch), MC3.0-Rahmen, Temperatur-Index,
  `extraInfo`, die Weiche und die Gesamtkette vom Draht bis zum Status.
  Gesamt **91 Tests**.

## [0.3.4] – 2026-10-13
### Fixed
- **Login schließt jetzt zuverlässig ab (kein `invalid_grant` mehr).** Nach dem
  Fix in 0.3.3 trieben zwei Stellen den Abschluss (der offene Einrichtungsdialog
  **und** die Empfangs-Adresse), wodurch der Einmal-Code **zweimal** eingelöst
  wurde – der zweite Tausch scheiterte mit `invalid_grant`, es entstand kein
  Gerät. Die Einlösung passiert jetzt über `_redeem_once` an einem gemeinsamen
  `asyncio.Task` – garantiert **genau einmal**, auch bei parallelen Aufrufen.
  `async_step_finish` legt nur noch den Eintrag an (kein Netzverkehr); die
  Empfangs-Adresse lässt dem Dialog Vortritt.
### Tests
- Neu: `tests/test_redeem_once.py` (Einmal-Einlösung bei zwei/parallelen
  Treibern). Gesamt 45 Tests.

## [0.3.3] – 2026-10-12
### Fixed
- **Dialog-Hänger nach dem Login behoben.** Home Assistant setzt einen
  Config-Flow nach einem External Step nicht von allein fort (die Schleife in
  `async_configure` läuft nur bei `SHOW_PROGRESS_DONE` weiter, nicht bei
  `EXTERNAL_STEP_DONE`). War der Einrichtungsdialog zu, wurde der Code zwar
  angenommen, aber kein Gerät angelegt. Die Empfangs-Adresse treibt den Flow
  jetzt selbst weiter und fängt `UnknownFlow` ab.
- Callback-Seite meldet das Ergebnis ehrlich (bei Abbruch nicht mehr
  „Angemeldet").
### Changed
- Menü/Doku nach Messlage: **Browser-Helfer = empfohlen** (in Chrome der einzig
  verlässliche Weg), Lesezeichen als fehleranfällig gekennzeichnet, Manuell als
  browserunabhängige Rückfallebene (zusätzlich DevTools-Netzwerkweg).

## [0.3.2] – 2026-10-12
### Changed
- Weg **Manuell** nutzt `response_mode=form_post`: Der Code steht danach im
  Seitenquelltext und ist in Chrome zuverlässig kopierbar (die `lidl-com…`-
  Adresse zeigt Chrome nicht in der Adressleiste).

## [0.3.1] – 2026-10-12
### Added
- Diagnose-Logging (`MC-`-Zeilen) für den Anmelde-Callback.

## [0.3.0] – 2026-10-12
### Added
- Dritter Login-Weg **„Ohne Zusatzprogramm"**: Home Assistant liefert eine
  Hilfsseite mit Lesezeichen aus; dank `form_post` steht der Code auf einer
  normalen Seite. `extract_code()` erkennt Weiterleitungs-Adresse,
  Seitenquelltext oder nackten Code.

## [0.2.1] – 2026-10-12
### Fixed
- 404 am Anmelde-Callback: Empfangs-Adresse (HTTP-View) wird schon im
  Config-Flow registriert, nicht erst in `async_setup`.

## [0.2.0] – 2026-10-12
### Added
- Automatischer Login über den **Browser-Helfer** (`browser-helper/`, MV3) +
  HA-Empfangsadresse (HAs `async_external_step`). Das Add-on fängt die
  Weiterleitung über `onHeadersReceived` (Location-Header) ab.

## [0.1.0] – 2026-10-11
### Added
- Erste Fassung: Aktion `send_recipe` (schema.org/JSON → Gerät-Rezept mit
  Maschinenschritten), Schritt-Übersetzer, Sensor „Eigene Rezepte",
  Diagnose „Cloud-Verbindung", Anmelde-Dialog. Installation über HACS.

[0.3.4]: https://github.com/MrVain74/ha-monsieur-cuisine/commits/main
[0.3.3]: https://github.com/MrVain74/ha-monsieur-cuisine/commits/main
[0.3.2]: https://github.com/MrVain74/ha-monsieur-cuisine/commits/main
[0.3.1]: https://github.com/MrVain74/ha-monsieur-cuisine/commits/main
[0.3.0]: https://github.com/MrVain74/ha-monsieur-cuisine/commits/main
[0.2.1]: https://github.com/MrVain74/ha-monsieur-cuisine/commits/main
[0.2.0]: https://github.com/MrVain74/ha-monsieur-cuisine/commits/main
[0.1.0]: https://github.com/MrVain74/ha-monsieur-cuisine/commits/main
