import "./kitchen.js";
import {prepareCover} from "./cover.js";

const base = "/mc-recipes";

const words = {
  planner: ["Weekly planner", "Wochenplan"], own: ["Own recipe", "Eigenes Rezept"],
  found: ["Results", "Treffer"], planEmpty: ["No planned recipes in the next 30 days.", "Keine geplanten Rezepte in den nächsten 30 Tagen."],
  planner_unavailable: ["Weekly planner unavailable", "Wochenplan nicht verfügbar"],
  photo: ["Cover image (at least 1560 × 945)", "Titelbild (mindestens 1560 × 945)"],
  crop: ["Crop position", "Bildausschnitt"], ai: ["AI-generated image", "KI-generiertes Bild"],
  privateSave: ["Save privately with image", "Privat mit Bild speichern"],
  privateDone: ["Private recipe verified", "Privates Rezept geprüft"],
  editRecipe: ["Recipe data (JSON)", "Rezeptdaten (JSON)"], recheck: ["Review changes", "Änderungen prüfen"],
  invalid_cover: ["Choose a photo of at least 1560 × 945 pixels, up to 16 MB.", "Wähle ein Foto mit mindestens 1560 × 945 Pixeln und höchstens 16 MB."],
  web: ["View recipe online", "Rezept im Web ansehen"],
  favoritesFailed: ["Your favourites could not be loaded.", "Deine Favoriten konnten nicht geladen werden."],
  official: ["MC Official", "MC Original"], community: ["Community", "Community"], catalog: ["Catalogue", "Katalog"],
  favorite: ["Favourite", "Favorit"], missing: ["Unavailable", "Nicht verfügbar"],
  shopping: ["Shopping list", "Einkaufsliste"], categories: ["By category", "Nach Kategorie"],
  recipes: ["By recipe", "Nach Rezept"], other: ["Other", "Sonstiges"],
  bought: ["Bought", "Gekauft"], needed: ["Still needed", "Noch offen"],
  listEmpty: ["Your shopping list is empty.", "Deine Einkaufsliste ist leer."],
  shopping_unavailable: ["Shopping list unavailable", "Einkaufsliste nicht verfügbar"],
  account: ["Account", "Konto"], device: ["Smart", "Smart"], choose: ["Choose…", "Auswählen…"],
  title: ["Recipes", "Rezepte"], search: ["Search", "Suchen"], query: ["Recipe title", "Rezepttitel"],
  empty: ["No recipes found.", "Keine Rezepte gefunden."], more: ["Next", "Weiter"], back: ["Back", "Zurück"],
  open: ["Open on Smart", "Auf dem Smart öffnen"], draft: ["Draft", "Entwurf"],
  switch: ["Allow HA to take over an active phone connection", "HA darf eine aktive Handyverbindung übernehmen"],
  link: ["Recipe link", "Rezeptlink"], preview: ["Preview", "Vorschau"], save: ["Save as draft", "Als Entwurf speichern"],
  connecting: ["Checking the connection to the Smart…", "Verbindung zum Smart wird geprüft…"],
  awaiting_confirmation: ["Confirm on the Smart", "Bitte am Smart bestätigen"],
  accepted: ["Accepted on Smart", "Am Smart bestätigt"], declined: ["Declined on Smart", "Am Smart abgelehnt"],
  no_reply: ["No reply from Smart", "Keine Antwort vom Smart"], delivery_unknown: ["Delivery unknown", "Versand ungeklärt"],
  request_failed: ["Request failed", "Anfrage fehlgeschlagen"], stale: ["Previous request", "Frühere Anfrage"],
  unknown: ["Status unavailable", "Status unbekannt"], saved: ["Draft saved", "Entwurf gespeichert"],
  editor: ["Add a photo and finish privately in the recipe editor.", "Im Rezepteditor ein Foto ergänzen und privat fertigstellen."],
  check: ["Check your drafts before another save", "Vor erneutem Speichern deine Entwürfe prüfen"],
  compare: ["Find drafts with this title", "Entwürfe mit diesem Titel suchen"],
  reviewed: ["I checked my drafts", "Ich habe meine Entwürfe geprüft"],
  preview_expired: ["Preview the recipe again before saving.", "Bitte vor dem Speichern erneut die Vorschau öffnen."],
  recipe_list_unavailable: ["Your recipe list could not be loaded. Try searching again.", "Deine Rezeptliste konnte nicht geladen werden. Bitte suche erneut."],
  recipe_page_unavailable: ["The recipe page could not be loaded.", "Die Rezeptseite konnte nicht geladen werden."],
  recipe_times_required: ["Add a preparation time and a total time of at least 1 minute (prepTime, totalTime) to the recipe data, then review the changes again.", "Bitte in den Rezeptdaten eine Vorbereitungszeit und eine Gesamtzeit von mindestens 1 Minute ergänzen (prepTime, totalTime) und die Änderungen erneut prüfen."],
  recipe_page_too_large: ["The recipe page is too large to import.", "Die Rezeptseite ist zu groß für den Import."],
  draft_changed: ["Refresh your drafts.", "Bitte deine Entwürfe erneut abrufen."],
  draft_journal_unavailable: ["Draft recovery is unavailable.", "Der Entwurfsabgleich ist nicht verfügbar."],
  draft_unknown: ["Check the account for the draft.", "Bitte prüfe die Entwürfe im Konto."],
  none: ["No accessible account", "Kein zugängliches Konto"], failed: ["Action failed", "Aktion fehlgeschlagen"],
  current: ["Request on Smart", "Anfrage am Smart"], pair: ["Pair the Smart in the integration settings first.", "Den Smart zuerst in den Integrationseinstellungen koppeln."],
  similar: ["Similar recipes", "Ähnliche Rezepte"], week: ["This week", "Diese Woche"], mine: ["My recipes", "Meine Rezepte"],
  hint: ["e.g. soup, curry, lángos", "z. B. Suppe, Curry, Lángos"], versions: ["versions", "Varianten"],
  today: ["Today", "Heute"], nothing: ["Nothing planned", "Nichts geplant"],
  readyAt: ["Ready at", "Fertig um"], startAt: ["Start at", "Start um"],
  dish: ["dish", "Gericht"], dishes: ["dishes", "Gerichte"], cookTime: ["cooking time", "Kochzeit"], openItems: ["items still to buy", "Positionen noch offen"],
  ingredients: ["Ingredients", "Zutaten"], select: ["Select for the Smart", "Für den Smart auswählen"],
  produce: ["Fruit & vegetables", "Obst & Gemüse"], meat: ["Meat & fish", "Fleisch & Fisch"],
  dairy: ["Dairy & eggs", "Milchprodukte & Eier"], bakery: ["Bread & bakery", "Brot & Backwaren"],
  pantry: ["Pantry", "Vorrat"], staples: ["Probably at home", "Vermutlich vorhanden"], done: ["Done", "Erledigt"],
  copyTo: ["Copy to to-do list", "In To-do-Liste übernehmen"], copyList: ["To-do list", "To-do-Liste"],
  copyStaples: ["Include items usually at home", "Auch Vorrat übernehmen"],
  copyNone: ["To copy the list, add a Local To-do list in Home Assistant.", "Zum Übernehmen in Home Assistant eine lokale To-do-Liste anlegen."],
  added: ["added", "neu"], updated: ["updated", "aktualisiert"], unchangedItems: ["already there", "schon vorhanden"],
  problems: ["need checking", "zu prüfen"],
  removeRecipe: ["Remove recipe from list", "Rezept von der Liste nehmen"], clearList: ["Clear shopping list", "Einkaufsliste leeren"],
  confirmAgain: ["Tap again to confirm", "Zum Bestätigen erneut tippen"],
  shopping_item_unknown: ["This line changed. The list was refreshed.", "Diese Position hat sich geändert. Die Liste wurde neu geladen."],
  recipe_page_not_public: ["Recipe links must point to a public website, not to an address in the home network.", "Rezeptlinks müssen auf eine öffentliche Website zeigen, nicht auf eine Adresse im Heimnetz."],
  recipe_data_invalid: ["The recipe data could not be read. Check the recipe page or the JSON.", "Die Rezeptdaten konnten nicht gelesen werden. Bitte Rezeptseite oder JSON prüfen."],
  recipe_save_failed: ["Saving did not complete. Check the cover photo and My Recipes before saving again.", "Das Speichern wurde nicht abgeschlossen. Bitte Titelbild und Meine Rezepte prüfen, bevor erneut gespeichert wird."],
  shopping_list_changed: ["The list changed in the meantime and was reloaded. Check it and tap again.", "Die Liste hat sich inzwischen geändert und wurde neu geladen. Bitte prüfen und erneut tippen."],
  shopping_write_failed: ["Monsieur Cuisine did not accept the change.", "Monsieur Cuisine hat die Änderung nicht angenommen."],
  copy_target_invalid: ["Choose another to-do list.", "Bitte eine andere To-do-Liste wählen."],
  copy_target_unsupported: ["This list cannot store descriptions. Use a Local To-do list.", "Diese Liste kann keine Beschreibungen speichern. Bitte eine lokale To-do-Liste nutzen."],
};

// The server assigns each shopping line its aisle (mcbridge/account.py, aisle()).
const aisleOrder = ["produce", "meat", "dairy", "bakery", "pantry", "other", "staples"];
const simplify = text => (text || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/\s+/g, " ").trim();

class McRecipePanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode: "open"});
    this.accounts = [];
    this.page = 1;
  }
  set hass(value) {
    const first = !this.ha || this.ha.user.id !== value.user.id || this.ha.language !== value.language;
    this.ha = value;
    if (first) {
      this.generation = (this.generation || 0) + 1;
      this.busy = false;
      this.accounts = [];
      this.account = this.attempt = this.selected = null;
      this.favoritesNoted = new Set();
      this.build();
      this.run(async () => {
        this.accounts = await this.ws("accounts");
        this.options("account", this.accounts);
        if (this.accounts.length === 1) this.el("account").value = this.accounts[0].id;
        await this.changeAccount();
        if (!this.accounts.length) this.message(this.t("none"));
      });
    } else {
      this.el("menu").hass = value;
      this.status();
    }
  }
  t(key) { return words[key][this.ha.language?.startsWith("de") ? 1 : 0]; }
  el(id) { return this.shadowRoot.getElementById(id); }
  message(text) { this.el("message").textContent = text; }
  ws(action, data = {}) {
    return this.call({type: "monsieur_cuisine/recipes", action, ...data});
  }
  async call(request) {
    const generation = this.generation;
    const response = await this.ha.callWS(request);
    if (generation !== this.generation) throw new Error("Session changed");
    return response;
  }
  options(id, values) {
    const labels = values.map(v => v.region ? v.name + " · " + v.region : v.name);
    const options = values.map((v, i) => {
      const label = labels.indexOf(labels[i]) === labels.lastIndexOf(labels[i]) ?
        labels[i] : labels[i] + " · " + v.id.slice(-8);
      return new Option(label, v.id);
    });
    this.el(id).replaceChildren(new Option(this.t("choose"), ""), ...options);
  }
  async run(fn) {
    if (this.busy) return;
    const generation = this.generation;
    this.busy = true;
    this.el("controls").disabled = true;
    this.message("");
    try { await fn(); }
    catch (err) {
      if (generation === this.generation) {
        // Translated service errors carry their key; the panel shows its own text for known keys.
        const key = Object.hasOwn(words, err.translation_key || "") ? err.translation_key : err.message || "";
        this.message(Object.hasOwn(words, key) ? this.t(key) : this.t("failed") + ". " + key);
      }
    } finally {
      if (generation === this.generation) {
        this.busy = false;
        this.el("controls").disabled = false;
        this.status();
      }
    }
  }
  build() {
    this.shadowRoot.innerHTML = `
      <style>
        :host{display:block;color:var(--primary-text-color);background:var(--primary-background-color);min-height:100%;font-size:16px;line-height:1.4}
        header{display:flex;align-items:center;gap:12px;padding:8px;background:var(--app-header-background-color);color:var(--app-header-text-color)}
        main{max-width:46rem;margin:auto;padding:16px} h1{font-size:1.4rem} h2{font-size:1.15rem}
        fieldset{margin:0;padding:0;border:0;min-width:0} section{padding:16px;margin:12px 0;background:var(--card-background-color);border-radius:12px}
        label,pre,output{display:block;margin:8px 0} select,input:not([type=checkbox]),button{box-sizing:border-box;max-width:100%;min-height:44px;font:inherit;padding:6px 10px}
        select,input:not([type=checkbox]),button{border-radius:8px;border:1px solid color-mix(in srgb,var(--primary-text-color,CanvasText) 55%,transparent);background:var(--card-background-color,Canvas);color:var(--primary-text-color,CanvasText)}
        button{background:color-mix(in srgb,var(--primary-text-color,CanvasText) 20%,var(--card-background-color,Canvas))}
        input:not([type=checkbox]){width:100%} button{cursor:pointer;margin:3px} button:disabled{cursor:default;opacity:.5}
        label:has(>select){display:grid;gap:4px;justify-items:start;margin-block:12px}
        select{appearance:none;padding-inline-end:2.4rem;min-height:44px;
          background-image:linear-gradient(45deg,transparent 50%,currentColor 50%),linear-gradient(135deg,currentColor 50%,transparent 50%);
          background-position:calc(100% - 17px) center,calc(100% - 12px) center;background-size:5px 5px;background-repeat:no-repeat}
        #actions{display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin:0 3px 8px}
        #actions output:empty{display:none}
        #controls:disabled{cursor:progress}
        button:focus-visible,input:focus-visible,select:focus-visible{outline:2px solid var(--primary-text-color,CanvasText);outline-offset:2px}
        #open:enabled,#save:enabled,#privateSave:enabled,#views [aria-current=page]{border:2px solid color-mix(in srgb,var(--primary-color,Highlight) 60%,var(--primary-text-color,CanvasText));
          background:color-mix(in srgb,var(--primary-color,Highlight) 40%,var(--card-background-color,Canvas))}
        #photoTools:has(#privateSave:enabled)~#save:enabled{border:1px solid color-mix(in srgb,var(--primary-text-color,CanvasText) 55%,transparent);
          background:color-mix(in srgb,var(--primary-text-color,CanvasText) 20%,var(--card-background-color,Canvas))}
        #items{display:grid;gap:6px;margin:12px 0} #items button{display:flex;align-items:center;gap:12px;text-align:start}
        #items [aria-pressed=true]{outline:2px solid var(--primary-color);background:color-mix(in srgb,var(--primary-color,Highlight) 28%,var(--card-background-color,Canvas))} img{width:68px;height:52px;object-fit:cover;border-radius:6px;flex:none}
        pre{white-space:pre-wrap;font:inherit} [hidden]{display:none!important} output{overflow-wrap:anywhere}
        main{max-width:64rem} fieldset{max-width:100%}
        #find,#import{display:flex;align-items:end;gap:8px;flex-wrap:wrap}
        #find label,#import label{flex:1 1 14rem;margin:0}
        #find button,#import button{margin:0}
        #query,#url{display:block;margin-top:4px}
        label:has(#switch),label:has(#ai){display:flex;align-items:center;gap:8px;min-height:44px}
        textarea{font:inherit;padding:8px 10px;border-radius:8px}
        summary{cursor:pointer;padding-block:12px;min-height:44px;box-sizing:border-box;
          line-height:1.4;overflow-wrap:anywhere}
        summary:focus-visible,textarea:focus-visible{outline:2px solid var(--primary-text-color,CanvasText);outline-offset:2px}
        #shopping>summary{font-size:1.15rem;font-weight:600}
        #group{margin:4px 0 12px}
        #groups summary{font-weight:600}
        #groups ul{list-style:none;margin:0 0 8px;padding:0}
        #groups li{display:flex;align-items:baseline;gap:10px;padding:6px 0;overflow-wrap:anywhere}
        #groups li::before{content:"";border:1px solid currentColor;inline-size:0.65rem;
          block-size:0.65rem;border-radius:50%;flex:none}
        #groups li.done::before{background:currentColor}
        #groups li.done span{text-decoration:line-through}
        .sr{position:absolute;inline-size:1px;block-size:1px;overflow:hidden;clip-path:inset(50%)}
        #views{display:flex;flex-wrap:wrap;gap:4px}
        #views [aria-current=page]{font-weight:600}
        #views button{margin:0;flex:1 1 auto;padding-inline:6px;white-space:nowrap}
        #items small{display:block;color:color-mix(in srgb,var(--primary-text-color,CanvasText) 80%,transparent);margin-top:4px;font-size:15px}
        #message:not(:empty){position:sticky;bottom:12px;z-index:1;margin:12px 0 0;padding:12px 14px;border-radius:8px;
          border:1px solid color-mix(in srgb,var(--primary-text-color,CanvasText) 55%,transparent);
          background:color-mix(in srgb,var(--primary-text-color,CanvasText) 20%,var(--card-background-color,Canvas))}
        #content[data-view]:not([data-view="title"]){display:block}
        #content[data-view="title"]>#shoppingPane,#content[data-view="title"]>#planPane,
        #content[data-view="shopping"]>:not(#shoppingPane),#content[data-view="planner"]>:not(#planPane){display:none}
        /* Manufacturer pictures are 1560 x 945; every picture keeps that ratio instead of a fixed height. */
        img{width:88px;height:auto;aspect-ratio:1560/945}
        #items .similar{margin:10px 0 2px;font-weight:600}
        /* Result rows: lighter fill than action buttons so a list does not read as a stack of grey blocks in the light theme. */
        #items button{background:color-mix(in srgb,var(--primary-text-color,CanvasText) 9%,var(--card-background-color,Canvas))}
        #items button:not([aria-pressed=true]):enabled:hover{background:color-mix(in srgb,var(--primary-text-color,CanvasText) 18%,var(--card-background-color,Canvas))}
        #ownRecipe>summary{font-size:1.15rem;font-weight:600}
        #groups li::before{content:"•";border:0;inline-size:auto;block-size:auto;border-radius:0}
        #groups li.done::before{content:"✓";background:none}
        #groups li.tickable::before{content:none}
        #groups li.tickable label{display:flex;align-items:center;gap:10px;min-height:44px;margin:0;cursor:pointer}
        #groups li.tickable input{inline-size:22px;block-size:22px;margin:0;flex:none;accent-color:var(--primary-color)}
        #groups li.tickable input:checked+span{text-decoration:line-through}
        #groups details>.remove{margin:0 14px 12px}
        @media(min-width:900px){#groups{columns:2 22rem;column-gap:32px}#groups details{break-inside:avoid}}
        #planHead{display:flex;flex-wrap:wrap;gap:4px 16px;margin:0 0 12px;color:color-mix(in srgb,var(--primary-text-color,CanvasText) 85%,transparent)}
        #today:empty{display:none}
        #today{display:grid;grid-template-columns:minmax(0,1fr);gap:12px;margin:0 0 16px;padding:12px;border-radius:12px;
          border:2px solid color-mix(in srgb,var(--primary-color,Highlight) 60%,var(--primary-text-color,CanvasText))}
        #today img{width:100%;height:auto;aspect-ratio:1560/945}
        #today h3{font-size:1.3rem;margin:4px 0}
        #today .ready{display:flex;flex-wrap:wrap;align-items:center;gap:8px 16px;margin:10px 0}
        #today .ready label{display:flex;align-items:center;gap:8px;margin:0}
        #today select{width:auto;min-height:44px}
        .day .start-time{margin-top:auto;padding:10px 12px;border-radius:8px;text-align:center;
          background:color-mix(in srgb,var(--primary-color,Highlight) 18%,var(--card-background-color,Canvas))}
        @media(min-width:700px){#today{grid-template-columns:minmax(0,26rem) minmax(0,1fr);align-items:start}}
        main:has(#content[data-view="planner"]){max-width:min(100%,112rem)}
        #days{display:grid;gap:8px;grid-template-columns:repeat(auto-fit,minmax(min(15rem,100%),1fr))}
        .day .links>*{flex:1 1 100%;justify-content:center;text-align:center}
        .day>div{display:flex;flex-direction:column;flex:1;gap:4px}
        .day .links{margin-top:auto}
        .day{padding:10px;border-radius:10px;border:1px solid color-mix(in srgb,var(--primary-text-color,CanvasText) 35%,transparent);display:flex;flex-direction:column;gap:6px}
        .day.today{border:2px solid color-mix(in srgb,var(--primary-color,Highlight) 60%,var(--primary-text-color,CanvasText))}
        .day.past{opacity:.6} .day.empty{border-style:dashed}
        .day img{width:100%;height:auto;aspect-ratio:1560/945}
        .day span,.day small,#today small{display:block}
        #today small{font-size:15px}
        .day small{color:color-mix(in srgb,var(--primary-text-color,CanvasText) 80%,transparent);font-size:15px}
        .links{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0}
        .links>*{margin:0}
        a.button{display:inline-flex;align-items:center;min-height:44px;box-sizing:border-box;padding:6px 12px;border-radius:8px;text-decoration:none;
          color:var(--primary-text-color,CanvasText);border:1px solid color-mix(in srgb,var(--primary-text-color,CanvasText) 55%,transparent);
          background:color-mix(in srgb,var(--primary-text-color,CanvasText) 20%,var(--card-background-color,Canvas))}
        a.button:hover,button:enabled:hover{background:color-mix(in srgb,var(--primary-text-color,CanvasText) 30%,var(--card-background-color,Canvas))}
        #open:enabled:hover,#save:enabled:hover,#privateSave:enabled:hover,.pick:enabled:hover{
          background:color-mix(in srgb,var(--primary-color,Highlight) 50%,var(--card-background-color,Canvas))}
        #photoTools:has(#privateSave:enabled)~#save:enabled:hover{
          background:color-mix(in srgb,var(--primary-text-color,CanvasText) 30%,var(--card-background-color,Canvas))}
        a.button:focus-visible{outline:2px solid var(--primary-text-color,CanvasText);outline-offset:2px}
        .pick{border:2px solid color-mix(in srgb,var(--primary-color,Highlight) 60%,var(--primary-text-color,CanvasText));
          background:color-mix(in srgb,var(--primary-color,Highlight) 40%,var(--card-background-color,Canvas))}
        /* Disclosures: filled header at rest, stronger on hover, content padded inside the same rounded box. */
        .day details,#today details,#groups details,#ownRecipe,#edit{border:0;border-radius:10px;margin:8px 0;overflow:hidden;
          background:color-mix(in srgb,var(--primary-text-color,CanvasText) 7%,var(--card-background-color,Canvas))}
        .day details>summary,#today details>summary,#groups details>summary,#ownRecipe>summary,#edit>summary{padding:10px 14px;
          background:color-mix(in srgb,var(--primary-text-color,CanvasText) 16%,var(--card-background-color,Canvas))}
        .day details>summary:hover,#today details>summary:hover,#groups details>summary:hover,#ownRecipe>summary:hover,#edit>summary:hover{
          background:color-mix(in srgb,var(--primary-text-color,CanvasText) 26%,var(--card-background-color,Canvas))}
        .day details>ul,#today details>ul,#groups details>ul{margin:0;padding:8px 14px 10px}
        .day details>ul,#today details>ul{padding-inline-start:30px}
        #ownRecipe>:not(summary),#edit>:not(summary){margin-inline:14px}
        #ownRecipe>:last-child,#edit>:last-child{margin-bottom:14px}
        @media(prefers-reduced-motion:reduce){*{scroll-behavior:auto}}
      </style>
      <header><ha-menu-button id="menu"></ha-menu-button><h1>Monsieur Cuisine</h1></header>
      <main><fieldset id="controls"><label>${this.t("account")} <select id="account"></select></label>
      <nav id="views" hidden>${["title","shopping","planner"].map(key => `<button type="button" data-page="${key}">${this.t(key)}</button>`).join("")}</nav>
      <div id="content" data-view="title" hidden><mc-kitchen-view id="kitchen"></mc-kitchen-view><section><h2 class="sr">${this.t("title")}</h2><label id="deviceLabel">${this.t("device")} <select id="device"></select></label>
      <form id="find"><label>${this.t("query")}<input id="query" maxlength="200" type="search" placeholder="${this.t("hint")}"></label><button>${this.t("search")}</button></form>
      <output id="count" aria-live="polite"></output><div id="items"></div><button id="back">${this.t("back")}</button><button id="more">${this.t("more")}</button>
      <div id="actions" hidden><button id="open">${this.t("open")}</button><a id="web" class="button" target="_blank" rel="noopener noreferrer">${this.t("web")} ↗</a><output id="status" aria-live="polite"></output>
      <label><input id="switch" type="checkbox"> ${this.t("switch")}</label></div></section>
      <section id="ownSection"><details id="ownRecipe"><summary>${this.t("own")}</summary><form id="import"><label>${this.t("link")}<input type="url" required id="url"></label><button>${this.t("preview")}</button></form>
      <details id="edit"><summary>${this.t("editRecipe")}</summary><textarea id="json" aria-label="${this.t("editRecipe")}" rows="8" style="box-sizing:border-box;width:100%"></textarea><button id="recheck">${this.t("recheck")}</button></details>
      <pre id="preview"></pre><div id="photoTools" hidden><label>${this.t("photo")}<input id="photo" type="file" accept="image/*"></label>
      <label>${this.t("crop")}<input id="crop" type="range" min="0" max="100" value="50"></label>
      <img id="coverPreview" alt="" hidden style="width:min(100%,280px);height:auto">
      <label><input id="ai" type="checkbox"> ${this.t("ai")}</label>
      <button id="privateSave" disabled>${this.t("privateSave")}</button></div><button id="save" hidden>${this.t("save")}</button><p id="pending"></p>
      <button id="compare" hidden>${this.t("compare")}</button><button id="reviewed" hidden>${this.t("reviewed")}</button></details></section><section id="shoppingPane"><div id="shopping"><h2 class="sr">${this.t("shopping")}</h2>
      <div id="copyBox" class="links"><label>${this.t("copyList")} <select id="copyTarget"></select></label>
      <label><input id="copyStaples" type="checkbox"> ${this.t("copyStaples")}</label><button id="copy" type="button">${this.t("copyTo")}</button></div>
      <p id="copyNone" hidden>${this.t("copyNone")}</p>
      <div class="links"><button id="clearList" type="button" hidden>${this.t("clearList")}</button></div>
      <select id="group" aria-label="${this.t("shopping")}"><option value="categories">${this.t("categories")}</option><option value="recipes">${this.t("recipes")}</option></select>
      <div id="groups"></div></div></section><section id="planPane"><h2 class="sr">${this.t("planner")}</h2><p id="planHead"></p><div id="today"></div><div id="days" aria-live="polite"></div></section></div></fieldset><output id="message" aria-live="polite"></output></main>`;
    this.el("menu").hass = this.ha;
    this.el("account").onchange = () => this.run(() => this.changeAccount());
    this.el("device").onchange = () => { this.attempt = null;
      try { localStorage.setItem(this.preferenceKey(), this.el("device").value); } catch {}
      this.el("switch").checked = false;
      this.status(); };
    this.el("views").querySelectorAll("[data-page]").forEach(button => {
      button.onclick = () => this.go(button.dataset.page);
    });
    this.el("group").onchange = () => this.updateShopping();
    this.el("copy").onclick = () => this.run(() => this.copyList());
    this.el("clearList").onclick = () => this.confirmTwice(this.el("clearList"), "clearList", () => this.listAction({action:"clear", version:this.listVersion}));
    this.el("copyTarget").onchange = () => { try { localStorage.setItem("mc.copyTarget", this.el("copyTarget").value); } catch {} };
    this.el("find").onsubmit = e => { e.preventDefault(); this.run(() => this.search(1)); };
    this.el("back").onclick = () => this.run(() => this.search(this.page - 1));
    this.el("more").onclick = () => this.run(() => this.search(this.page + 1));
    this.el("open").onclick = () => this.run(() => this.open());
    this.el("json").oninput = () => this.clearPreview();
    this.el("recheck").onclick = () => this.run(() => this.preview(JSON.parse(this.el("json").value)));
    this.el("photo").onchange = this.el("crop").onchange = () => this.run(async () => {
      this.cover = null;
      this.el("privateSave").disabled = true;
      this.el("coverPreview").hidden = true;
      this.cover = await prepareCover(this.el("photo").files[0], Number(this.el("crop").value) / 100);
      this.el("coverPreview").src = "data:image/jpeg;base64," + this.cover.thumbnail;
      this.el("coverPreview").hidden = false;
      this.el("privateSave").disabled = false;
    });
    this.el("privateSave").onclick = () => this.run(() => this.save(true));
    this.el("url").oninput = () => this.clearPreview();
    this.el("import").onsubmit = e => { e.preventDefault(); this.run(() => this.preview()); };
    this.el("save").onclick = () => this.run(() => this.save());
    this.el("compare").onclick = () => this.run(async () => {
      this.el("query").value = this.pending.title;
      await this.search(1, false);
    });
    this.el("reviewed").onclick = () => this.run(async () => {
      this.clearPreview();
      await this.ws("recover", {account:this.account.id, token:this.pending.token});
      await this.search(1);
    });
  }
  // The address selects the view: /mc-recipes, /mc-recipes/shopping, /mc-recipes/planner.
  view() {
    const path = location.pathname;
    if (path !== base && !path.startsWith(base + "/")) return null;
    const page = path.slice(base.length + 1).replace(/\/+$/, "");
    return ["shopping","planner"].includes(page) ? page : "title";
  }
  go(page) {
    const path = page === "title" ? base : base + "/" + page;
    if (location.pathname !== path) {
      history.pushState(null, "", path);
      window.dispatchEvent(new CustomEvent("location-changed", {detail:{replace:false}}));
    }
    this.show(page);
  }
  show(page, reload = false) {
    const content = this.el("content"), previous = content.dataset.view;
    if (previous === page && !reload) return;
    const scroll = this.scrollContainer();
    if (previous !== page) this.positions[previous] = scroll.scrollTop;
    content.dataset.view = page;
    for (const button of this.el("views").querySelectorAll("[data-page]")) {
      if (button.dataset.page === page) button.setAttribute("aria-current", "page");
      else button.removeAttribute("aria-current");
    }
    if (page === "shopping") { this.shoppingSnapshot = null; this.copyTargets(); this.updateShopping(); }
    else clearTimeout(this.shoppingTimer);
    if (page === "planner") this.loadPlanner();
    scroll.scrollTop = this.positions[page] || 0;
  }
  scrollContainer() {
    for (let el = this; el; el = el.parentElement || el.getRootNode().host) {
      if (["scroll","auto"].includes(getComputedStyle(el).overflowY)) return el;
    }
    return document.scrollingElement;
  }
  async loadPlanner() {
    const account = this.account.id, request = this.planRequest = Symbol();
    const days = this.el("days"), hero = this.el("today"), head = this.el("planHead");
    days.replaceChildren(); hero.replaceChildren(); head.textContent = "";
    try {
      const [rows, shopping] = await Promise.all([this.ws("planner", {account}),
        this.ws("shopping", {account}).catch(() => null)]);
      if (this.planRequest !== request || this.account?.id !== account) return;
      if (!rows.length) { days.textContent = this.t("planEmpty"); return; }
      const ingredients = new Map((shopping?.recipes || []).map(group => [simplify(group.name), group.items]));
      const minutes = rows.reduce((sum, row) => sum + (Number(row.duration) || 0), 0);
      const open = (shopping?.categories || []).reduce((sum, group) => sum + group.items.filter(item => !item.done).length, 0);
      head.textContent = [rows.length + " " + this.t(rows.length === 1 ? "dish" : "dishes"), minutes ? this.t("cookTime") + " " + this.minutes(minutes) : "",
        shopping ? open + " " + this.t("openItems") : ""].filter(Boolean).join(" · ");
      const iso = date => [date.getFullYear(), String(date.getMonth() + 1).padStart(2, "0"), String(date.getDate()).padStart(2, "0")].join("-");
      const today = iso(new Date());
      const planned = Map.groupBy ? Map.groupBy(rows, row => row.day) : rows.reduce((map, row) => map.set(row.day, [...(map.get(row.day) || []), row]), new Map());
      const first = today < rows[0].day ? today : rows[0].day;
      const cursor = new Date(first + "T12:00:00"), last = new Date(rows.at(-1).day + "T12:00:00");
      for (; cursor <= last; cursor.setDate(cursor.getDate() + 1)) {
        const day = iso(cursor), entries = planned.get(day) || [];
        const card = document.createElement("article");
        card.className = "day" + (day === today ? " today" : day < today ? " past" : "") + (entries.length ? "" : " empty");
        const label = document.createElement("strong");
        label.textContent = (day === today ? this.t("today") + " · " : "") +
          cursor.toLocaleDateString(this.ha.language, {weekday:"short", month:"short", day:"numeric"});
        card.append(label);
        if (!entries.length) {
          const none = document.createElement("small");
          none.textContent = this.t("nothing");
          card.append(none);
        }
        // Today's dish stands large above the week; its day card keeps only title and time.
        entries.forEach((recipe, i) => card.append(...this.dish(recipe, ingredients, false, day === today && i === 0)));
        days.append(card);
      }
      const tonight = planned.get(today)?.[0];
      if (tonight) hero.append(...this.dish(tonight, ingredients, true));
    } catch {
      if (this.planRequest === request && this.account?.id === account) days.textContent = this.t("planner_unavailable");
    }
  }
  // Ready time from the list's choice (15-minute steps), 19:00 by default.
  readyAt() {
    let ready = "19:00";
    try { ready = localStorage.getItem("mc.readyAt") || ready; } catch {}
    return /^(1\d|2[0-3]):(00|15|30|45)$/.test(ready) ? ready : "19:00";
  }
  startText(duration) {
    const [h, m] = this.readyAt().split(":").map(Number);
    const at = ((h * 60 + m - duration) % 1440 + 1440) % 1440;
    return this.t("startAt") + " " + this.clock(Math.floor(at / 60), at % 60);
  }
  // Start time and ready-time choice share one format: HA's 12/24-hour setting, else the HA language default.
  clock(hour, minute) {
    const format = this.ha.locale?.time_format;
    const options = {hour:"numeric", minute:"2-digit", ...(format === "12" ? {hour12:true} : format === "24" ? {hour12:false} : {})};
    return new Date(2000, 0, 1, hour, minute).toLocaleTimeString(this.ha.language, options);
  }
  minutes(total) {
    const hours = Math.floor(total / 60), rest = total % 60;
    return (hours ? hours + " h " : "") + (rest || !hours ? rest + " min" : "").trim();
  }
  // One planned dish: picture, title, time, links and its ingredients from the shopping list.
  dish(recipe, ingredients, large, compact = false) {
    const parts = [];
    if (recipe.image?.startsWith("https://")) {
      const img = document.createElement("img");
      img.loading = "lazy"; img.alt = ""; img.referrerPolicy = "no-referrer"; img.src = recipe.image;
      parts.push(img);
    }
    const body = document.createElement("div");
    const title = document.createElement(large ? "h3" : "span");
    title.textContent = recipe.title;
    if (large) {
      const tag = document.createElement("small");
      tag.textContent = this.t("today");
      body.append(tag);
    }
    body.append(title);
    if (recipe.duration) {
      const time = document.createElement("small");
      time.className = "time";
      time.textContent = this.minutes(Number(recipe.duration));
      body.append(time);
      if (large) {
        // Ready time and start time on one line: the choice beside its label, the start time beside it.
        // Own choice instead of the native time field: its display follows the browser or OS, not HA.
        const row = document.createElement("div"), label = document.createElement("label");
        const input = document.createElement("select"), start = document.createElement("strong");
        row.className = "ready"; start.className = "start-time";
        for (let at = 10 * 60; at < 24 * 60; at += 15) {
          const value = String(Math.floor(at / 60)).padStart(2, "0") + ":" + String(at % 60).padStart(2, "0");
          input.append(new Option(this.clock(Math.floor(at / 60), at % 60), value));
        }
        input.value = this.readyAt();
        label.append(this.t("readyAt"), input);
        start.dataset.duration = recipe.duration;
        input.onchange = () => {
          try { localStorage.setItem("mc.readyAt", input.value); } catch {}
          this.shadowRoot.querySelectorAll(".start-time").forEach(el => { el.textContent = this.startText(Number(el.dataset.duration)); });
        };
        start.textContent = this.startText(Number(recipe.duration));
        row.append(label, start);
        body.append(row);
      } else if (compact) {
        // Today's day card: the actions are in the large card above, so it shows when to start.
        const start = document.createElement("strong");
        start.className = "start-time";
        start.dataset.duration = recipe.duration;
        start.textContent = this.startText(Number(recipe.duration));
        body.append(start);
      }
    }
    const links = document.createElement("div");
    links.className = "links";
    const url = this.recipeUrl(recipe);
    if (url) {
      const link = document.createElement("a");
      link.href = url; link.target = "_blank"; link.rel = "noopener noreferrer"; link.className = "button";
      link.textContent = this.t("web") + " ↗";
      links.append(link);
    }
    if (recipe.id && this.account.devices.length) {
      const pick = document.createElement("button");
      pick.type = "button"; pick.className = "pick"; pick.textContent = this.t("select");
      pick.onclick = async () => { await this.run(() => this.pick(recipe)); this.choose(recipe); };
      links.append(pick);
    }
    if (links.childElementCount && !compact) body.append(links);
    const items = compact ? null : ingredients.get(simplify(recipe.title));
    if (items?.length) {
      const box = document.createElement("details"), summary = document.createElement("summary"), list = document.createElement("ul");
      summary.textContent = this.t("ingredients") + " (" + items.filter(item => !item.done).length + "/" + items.length + ")";
      for (const item of items) {
        const row = document.createElement("li");
        row.textContent = (item.done ? "✓ " : "") + item.text;
        list.append(row);
      }
      box.append(summary, list);
      body.append(box);
    }
    parts.push(body);
    return parts;
  }
  // From the plan to the recipe tab, with the dish selected and ready for the Smart.
  async pick(recipe) {
    this.go("title");
    this.el("query").value = recipe.title;
    await this.search(1);
  }
  // Runs after the controls are enabled again, so the click reaches the result.
  choose(recipe) {
    if (this.el("content").dataset.view !== "title") return;
    const buttons = Array.from(this.el("items").querySelectorAll("button[aria-pressed]"));
    const target = buttons.find(b => b.dataset.id === String(recipe.id)) ||
      buttons.find(b => b.querySelector("strong")?.textContent === recipe.title);
    target?.click();
    target?.scrollIntoView({block:"center"});
  }
  recipeUrl(recipe) {
    const lang = this.account.region === "DE" ? "de" : "en";
    const ownUrl = recipe.source === "own" && /^\d+$/.test(String(recipe.id))
      ? `https://www.monsieur-cuisine.com/${lang}/preview-recipe?recipe-id=${recipe.id}` : "";
    const url = ownUrl || recipe.web_url;
    return typeof url === "string" && /^https:\/\/www\.monsieur-cuisine\.com\//.test(url) && !/\/null\/?$/.test(url) ? url : "";
  }
  clearPreview() {
    this.cover = null;
    this.el("photo").value = "";
    this.el("coverPreview").removeAttribute("src");
    this.el("coverPreview").hidden = true;
    this.el("privateSave").disabled = this.el("photoTools").hidden = true;
    this.el("ai").checked = false;
    this.previewToken = null; this.el("preview").textContent = ""; this.el("save").hidden = true;
  }
  preferenceKey() {
    return "mc.preferredSmart." + this.ha.user.id + "." + this.account.id;
  }
  async changeAccount() {
    this.account = this.accounts.find(a => a.id === this.el("account").value);
    this.pending = this.selected = this.attempt = null;
    this.listVersion = undefined;
    const clear = this.el("clearList");
    clearTimeout(clear.disarm); delete clear.dataset.armed; clear.textContent = this.t("clearList");
    this.positions = {};
    this.el("views").hidden = !this.account;
    this.el("days").replaceChildren();
    this.shoppingSnapshot = null;
    this.el("groups").replaceChildren();
    if (this.account) this.show(this.view() || "title", true);
    this.clearPreview();
    this.el("items").after(this.el("actions"));
    this.el("actions").hidden = true;
    for (const id of ["items","status","pending"]) this.el(id).replaceChildren();
    this.el("compare").hidden = this.el("reviewed").hidden = true;
    this.el("json").value = this.el("url").value = this.el("query").value = "";
    this.el("edit").hidden = !this.account?.write;
    this.el("switch").checked = false;
    this.el("content").hidden = !this.account;
    this.el("import").hidden = !this.account?.write;
    if (!this.account) return;
    this.options("device", this.account.devices);
    let preferred;
    try { preferred = localStorage.getItem(this.preferenceKey()); } catch {}
    const target = this.account.devices.length === 1 ? this.account.devices[0] :
      this.account.devices.find(d => d.id === preferred);
    if (target) this.el("device").value = target.id;
    this.el("deviceLabel").hidden = this.account.devices.length < 2;
    await this.search(1);
  }
  async search(page, catalog = page === 1 || this.catalog) {
    this.catalog = catalog;
    const result = await this.ws("search", {account:this.account.id, query:this.el("query").value.trim(), include_catalog:catalog, page});
    this.page = page;
    this.selected = null;
    this.el("back").hidden = page === 1;
    this.el("more").hidden = !(result.has_more ?? (page * 30 < result.total));
    const items = this.el("items");
    const actions = this.el("actions");
    items.after(actions);
    actions.hidden = true;
    items.replaceChildren();
    // Catalogue copies with the same title and duration are one dish; prefer the one on the list or plan.
    const household = source => ["shopping","planner","favorite"].includes(source);
    const unique = [], copies = new Map();
    for (const recipe of result.items) {
      const key = simplify(recipe.title) + "|" + (recipe.duration ?? "");
      const prior = recipe.source === "own" || recipe.status === "draft" ? null : copies.get(key);
      if (!prior) { const entry = {...recipe, versions:1}; copies.set(key, entry); unique.push(entry); continue; }
      prior.versions += 1;
      if (household(recipe.source) && !household(prior.source)) Object.assign(prior, recipe, {versions:prior.versions});
    }
    // Titles containing every search word come first, the rest follows as similar recipes.
    const terms = simplify(this.el("query").value).split(" ").filter(Boolean);
    const hit = recipe => terms.every(term => simplify(recipe.title).includes(term));
    const matches = unique.filter(hit), similar = unique.filter(recipe => !hit(recipe));
    let ordered = terms.length ? [...matches, ...similar] : unique;
    // Without a search word the start view shows this week's plan above the own recipes.
    let planned = [];
    if (!terms.length && page === 1) {
      try {
        const now = new Date(), end = new Date(now); end.setDate(end.getDate() + 6);
        const iso = date => [date.getFullYear(), String(date.getMonth() + 1).padStart(2, "0"), String(date.getDate()).padStart(2, "0")].join("-");
        const rows = await this.ws("planner", {account:this.account.id});
        const seen = new Set();
        planned = rows.filter(row => row.id && row.day >= iso(now) && row.day <= iso(end) && !seen.has(row.id) && seen.add(row.id))
          .map(row => ({...row, source:"planner"}));
      } catch {}
      ordered = [...planned, ...ordered];
    }
    // A refused favourites list is a lasting state: say it once per account, not on every search.
    const notes = (result.incomplete || []).filter(source => source !== "favorite" || !this.favoritesNoted.has(this.account.id)).map(source => source === "favorite"
      ? this.t("favoritesFailed") : this.t("missing") + ": " + this.t(source));
    if (result.incomplete?.includes("favorite")) this.favoritesNoted.add(this.account.id);
    this.el("count").textContent = [...(terms.length ? [this.t("found") + ": " + ordered.length] : []), ...notes].join(" · ");
    if (!ordered.length) items.textContent = this.t("empty");
    this.pending = result.pending;
    for (const recipe of ordered) {
      const heading = terms.length ? (matches.length && recipe === similar[0] ? "similar" : "")
        : planned.length ? (recipe === planned[0] ? "week" : recipe === unique[0] ? "mine" : "") : "";
      if (heading) {
        const label = document.createElement("p");
        label.className = "similar";
        label.textContent = this.t(heading);
        items.append(label);
      }
      const button = document.createElement("button");
      button.dataset.id = recipe.id;
      if (recipe.image?.startsWith("https://")) {
        const img = document.createElement("img");
        img.loading = "lazy"; img.alt = ""; img.referrerPolicy = "no-referrer"; img.src = recipe.image;
        button.append(img);
      }
      const details = document.createElement("span"), title = document.createElement("strong"), meta = document.createElement("small");
      title.textContent = recipe.title;
      // Under "This week" the weekday replaces the source label.
      const fields = recipe.day && !terms.length ? [] : [this.t(recipe.source || "own")];
      if (recipe.catalog_source && recipe.catalog_source !== recipe.source) fields.push(this.t(recipe.catalog_source));
      if (recipe.favorite && recipe.source !== "favorite") fields.push(this.t("favorite"));
      if (recipe.day) fields.unshift(new Date(recipe.day + "T12:00:00").toLocaleDateString(this.ha.language, {weekday:"long"}));
      if (recipe.duration) fields.push(recipe.duration + " min");
      if (recipe.serving) fields.push([recipe.serving, typeof recipe.unit === "string" ? recipe.unit : ""].join(" ").trim());
      if (recipe.status === "draft") fields.push(this.t("draft"));
      if (recipe.versions > 1) fields.push(recipe.versions + " " + this.t("versions"));
      meta.textContent = fields.join(" · ");
      details.append(title, meta);
      button.append(details);
      button.setAttribute("aria-pressed", "false");
      button.onclick = () => {
        items.querySelector('[aria-pressed=true]')?.setAttribute("aria-pressed", "false");
        button.setAttribute("aria-pressed", "true");
        this.selected = recipe;
        const url = this.recipeUrl(recipe);
        const link = this.el("web");
        link.hidden = !url;
        if (link.hidden) link.removeAttribute("href");
        else link.href = url;
        button.after(actions);
        actions.hidden = false;
        this.status();
      };
      items.append(button);
    }
    this.el("compare").hidden = !this.pending;
    this.el("pending").textContent = this.pending ? this.t("check") + ". " + this.pending.title : "";
    this.el("reviewed").hidden = !this.pending?.token || !this.account.write;
    this.el("save").hidden = !this.previewToken || !!this.pending || !this.account.write;
    this.status();
  }
  connectedCallback() {
    if (this.view() === "title" && location.pathname !== base) history.replaceState(history.state, "", base);
    this.located = () => { const page = this.view(); if (page && this.account) this.show(page); };
    window.addEventListener("popstate", this.located);
    window.addEventListener("location-changed", this.located);
  }
  disconnectedCallback() {
    clearTimeout(this.shoppingTimer);
    window.removeEventListener("popstate", this.located);
    window.removeEventListener("location-changed", this.located);
  }
  async updateShopping() {
    clearTimeout(this.shoppingTimer);
    const request = this.shoppingRequest = Symbol();
    const account = this.account?.id;
    if (!account || this.el("content").dataset.view !== "shopping" || !this.isConnected) return;
    try {
      const data = await this.ws("shopping", {account});
      if (request !== this.shoppingRequest || account !== this.account?.id) return;
      const mode = this.el("group").value;
      this.listVersion = data.version;
      const snapshot = JSON.stringify([mode, data[mode]]);
      if (snapshot === this.shoppingSnapshot) return;
      this.shoppingSnapshot = snapshot;
      const groups = this.el("groups");
      const previous = new Map(Array.from(groups.children, el => [el.dataset.key, el.open]));
      const focused = this.shadowRoot.activeElement?.closest("#groups details")?.dataset.key;
      // By category: supermarket aisles, staples and bought items folded away at the end.
      let source = data[mode].map(group => ({name:group.name || this.t("other"), id:group.id, items:group.items, open:true}));
      if (mode === "categories") {
        const aisles = new Map(aisleOrder.map(key => [key, []])), done = [];
        for (const group of data[mode]) for (const item of group.items)
          (item.done ? done : aisles.get(aisleOrder.includes(item.aisle) ? item.aisle : "other")).push(item);
        source = [...aisleOrder.filter(key => aisles.get(key).length).map(key => (
          {name:this.t(key), items:aisles.get(key), open:key !== "staples"})),
          ...(done.length ? [{name:this.t("done"), items:done, open:false}] : [])];
      } else {
        source = source.map(group => ({...group, items:[...group.items].sort((a, b) => a.done - b.done)}));
      }
      const repeats = new Map();
      const sections = source.map(group => {
        const section = document.createElement("details");
        const occurrence = repeats.get(group.name) || 0;
        repeats.set(group.name, occurrence + 1);
        const key = JSON.stringify([mode, group.name, occurrence]);
        section.dataset.key = key;
        section.open = previous.get(key) ?? group.open;
        const title = document.createElement("summary");
        title.textContent = group.name + " (" + group.items.length + ")";
        section.append(title);
        const list = document.createElement("ul");
        section.append(list);
        const writable = this.account.write && this.account.list;
        for (const item of group.items) {
          const row = document.createElement("li");
          row.classList.toggle("done", item.done);
          const label = document.createElement("span");
          label.textContent = item.text;
          if (writable && item.uid) {
            // Ticking writes back to the manufacturer list through the integration's to-do entity.
            const box = document.createElement("input"), wrap = document.createElement("label");
            box.type = "checkbox"; box.checked = item.done;
            box.onchange = () => this.run(() => this.tick(item.uid, box.checked));
            row.classList.add("tickable");
            wrap.append(box, label);
            row.append(wrap);
          } else {
            const status = document.createElement("small");
            status.className = "sr";
            status.textContent = this.t(item.done ? "bought" : "needed") + " · ";
            row.append(status, label);
          }
          list.append(row);
        }
        if (writable && mode === "recipes" && group.id) {
          const remove = document.createElement("button");
          remove.type = "button"; remove.className = "remove"; remove.textContent = this.t("removeRecipe");
          remove.onclick = () => this.confirmTwice(remove, "removeRecipe", () => this.listAction({action:"remove_recipe", recipe_item:group.id}));
          section.append(remove);
        }
        return section;
      });
      groups.replaceChildren(...sections);
      if (!sections.length) groups.textContent = this.t("listEmpty");
      if (focused) sections.find(s => s.dataset.key === focused)?.firstElementChild.focus({preventScroll:true});
    } catch {
      if (request === this.shoppingRequest && account === this.account?.id) {
        this.shoppingSnapshot = null;
        this.listVersion = undefined;
        this.el("groups").textContent = this.t("shopping_unavailable");
      }
    } finally {
      if (request === this.shoppingRequest && this.isConnected && this.el("content").dataset.view === "shopping")
        this.shoppingTimer = setTimeout(() => this.updateShopping(), 120000);
    }
  }
  async tick(uid, done) {
    try {
      await this.call({type:"call_service", domain:"todo", service:"update_item",
        service_data:{entity_id:this.account.list, item:uid, status:done ? "completed" : "needs_action"}});
    } finally { this.shoppingSnapshot = null; await this.updateShopping(); }
  }
  async listAction(data) {
    try { await this.ws(data.action, {account:this.account.id, ...data}); }
    finally { this.shoppingSnapshot = null; await this.updateShopping(); }
  }
  // Destructive list actions need a second tap within five seconds; no browser dialog.
  confirmTwice(button, label, action) {
    if (button.dataset.armed === this.account?.id) {
      clearTimeout(button.disarm); delete button.dataset.armed; button.textContent = this.t(label);
      this.run(action);
      return;
    }
    // Armed for this account only: an account switch disarms it.
    button.dataset.armed = this.account.id; button.textContent = this.t("confirmAgain");
    button.disarm = setTimeout(() => { delete button.dataset.armed; button.textContent = this.t(label); }, 5000);
  }
  // To-do lists that can take a copy: create, update and descriptions (Local To-do can, our own list cannot).
  copyTargets() {
    const lists = Object.entries(this.ha.states).filter(([id, state]) => id.startsWith("todo.") &&
      ((state.attributes?.supported_features || 0) & 69) === 69).map(([id, state]) => ({...state, entity_id:id}));
    let remembered = "";
    try { remembered = localStorage.getItem("mc.copyTarget") || ""; } catch {}
    const select = this.el("copyTarget");
    select.replaceChildren(...lists.map(state => new Option(state.attributes.friendly_name || state.entity_id, state.entity_id)));
    if (lists.some(state => state.entity_id === remembered)) select.value = remembered;
    this.el("copyBox").hidden = !lists.length;
    this.el("clearList").hidden = !(this.account.write && this.account.list);
    this.el("copyNone").hidden = !!lists.length;
  }
  async copyList() {
    const reply = await this.call({type:"call_service", domain:"monsieur_cuisine", service:"copy_shopping_list", return_response:true,
      service_data:{config_entry_id:this.account.id, target:this.el("copyTarget").value, include_staples:this.el("copyStaples").checked}});
    const r = reply.response;
    this.message([r.added + " " + this.t("added"), r.updated + " " + this.t("updated"), r.unchanged + " " + this.t("unchangedItems"),
      ...(r.problems.length ? [r.problems.length + " " + this.t("problems") + ": " + r.problems.map(p => p.text).join(", ")] : [])].join(" · "));
  }
  device() { return this.account?.devices.find(d => d.id === this.el("device").value); }
  async open() {
    const d = this.device(), r = this.selected;
    const state = this.ha.states[d.sensor];
    const attempt = this.attempt = {device:d.id, id:r.id, previous:state?.attributes.started, waiting:true};
    this.status();
    try {
      const reply = await this.call({type:"call_service",domain:"monsieur_cuisine",service:"open_recipe_on_smart",
        return_response:true,service_data:{config_entry_id:this.account.id,device_id:d.id,
          recipe_id:r.id,connect_if_needed:this.el("switch").checked}});
      attempt.started = reply.response.started;
      attempt.result = reply.response.status;
    } finally { attempt.waiting = false; }
  }
  status() {
    const d = this.device(), r = this.selected, state = d && this.ha.states[d.sensor];
    this.el("kitchen").view = {hass:this.ha, entity:d?.kitchen, diagnostic:d?.diagnostic};
    const s = state?.attributes || {}, a = this.attempt;
    const pending = ["awaiting_confirmation","delivery_unknown"].includes(state?.state);
    let msg = "";
    if (d && r) {
      const same = String(r.id) === String(s.recipe_id);
      const active = a && a.device === d.id && a.id === r.id;
      if (active && same && s.started && a.started === s.started) msg = this.t(words[state.state] ? state.state : "unknown");
      else if (active && a.waiting) msg = this.t("connecting");
      else if (active && a.started && (!s.started || s.started === a.previous)) msg = this.t(a.result);
      else if (pending || (same && s.started)) msg = this.t(pending ? "current" : "stale") + ": " + s.title + " · " + this.t(words[state.state] ? state.state : "unknown");
    }
    this.el("status").textContent = d?.paired === false ? this.t("pair") : msg;
    this.el("open").disabled = !d || d.control === false || d.paired === false || !r || r.status === "draft" || !state || ["unknown","unavailable"].includes(state.state) || pending ||
      (a?.device === d.id && a.started && s.started === a.previous && a.result === "awaiting_confirmation");
  }
  async preview(recipe) {
    this.clearPreview();
    const result = await this.ws("preview", {account:this.account.id, ...(recipe ? {recipe} : {url:this.el("url").value})});
    this.el("json").value = JSON.stringify(result.recipe, null, 2) || "";
    this.el("photoTools").hidden = !this.account.write || !!this.pending;
    this.previewToken = result.token;
    this.el("preview").textContent = result.preview;
    this.el("save").hidden = !this.account.write || !!this.pending;
  }
  async save(privately = false) {
    const extra = privately ? {private_cover:{...this.cover,ai_generated:this.el("ai").checked}} : {};
    const generation = this.generation;
    const token = this.previewToken;
    this.clearPreview();
    try {
      const result = await this.ws("save", {account:this.account.id, token,...extra});
      if (privately) this.message(this.t("privateDone"));
      else this.message(this.t("saved") + ". " + this.t("editor"));
    } finally { if (generation === this.generation) await this.search(1); }
  }
}
customElements.define("mc-recipe-panel", McRecipePanel);
