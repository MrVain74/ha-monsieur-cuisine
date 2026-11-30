// Run with Playwright available to Node and CHROME_FOR_TESTING pointing to its binary.
const assert = require("node:assert/strict");
const path = require("node:path");
const { test } = require("node:test");
const { chromium } = require("playwright");

for (const language of ["en", "de"]) {
  test("recipe panel account, device and generation binding: " + language, async t => {
    const browser = await chromium.launch({executablePath:process.env.CHROME_FOR_TESTING});
    t.after(() => browser.close());
    const page = await browser.newPage({locale:language === "de" ? "de-DE" : "en-US", viewport:{width:language === "de" ? 390 : 1280,height:800}});
    page.setDefaultTimeout(15000);
    await page.route("**/*", route => {
      const url = new URL(route.request().url());
      if (url.host !== "panel.test") return route.abort();
      if (["/recipes.js", "/kitchen.js", "/cover.js"].includes(url.pathname)) {
        return route.fulfill({path:path.join(__dirname, "../custom_components/monsieur_cuisine/www", url.pathname),
          contentType:"text/javascript"});
      }
      if (!url.pathname.startsWith("/mc-recipes")) return route.fulfill({contentType:"text/html",body:"<p>Overview</p>"});
      return route.fulfill({contentType:"text/html",body:'<style>html{font-size:20px}</style><mc-recipe-panel></mc-recipe-panel><script type="module" src="/recipes.js"></script>'});
    });
    const boot = async () => {
    await page.evaluate(() => customElements.whenDefined("mc-recipe-panel"));
    await page.evaluate(lang => {
      history.back = history.go = () => { throw new Error("The panel must not rely on the browser history"); };
      const smart = id => ({id, name:id, sensor:"sensor." + id, kitchen:"sensor.cook_" + id, diagnostic:"binary_sensor.cloud_" + id});
      window.calls = [];
      window.panel = document.querySelector("mc-recipe-panel");
      window.ha = {language:lang,user:{id:"user1"}, states:{
        "sensor.cook_one":{state:"running",attributes:{step:3,steps:7,remaining_seconds:65}},
        "sensor.one":{state:"accepted", attributes:{recipe_id:3, title:"Soup",started:1}},
        "sensor.two":{state:"idle",attributes:{}},
        "todo.household":{entity_id:"todo.household",state:"0",attributes:{friendly_name:"Household",supported_features:127}},
        "todo.monsieur_cuisine_list":{entity_id:"todo.monsieur_cuisine_list",state:"74",attributes:{friendly_name:"MC list",supported_features:0}}},
        callWS:async req => {
          calls.push(req);
          if (req.action === "accounts") return [
            {id:"A",name:"CY",write:true,list:"todo.monsieur_cuisine_list",devices:[smart("one"),smart("two")]},
            {id:"B",name:"DE",write:true,devices:[smart("two")]}];
          const now = new Date(), today = [now.getFullYear(), String(now.getMonth() + 1).padStart(2, "0"), String(now.getDate()).padStart(2, "0")].join("-");
          if (req.action === "planner") return [{day:today,title:"Weekly soup",id:5,duration:30,image:"https://fixture.invalid/soup",
            web_url:"https://www.monsieur-cuisine.com/en/recipe/weekly-soup"},{day:today,title:"Second dish",id:6,duration:20}];
          if (req.action === "shopping") return {
            categories:[{name:"Vegetables",items:[{text:"540 g onions",done:false,aisle:"produce",uid:"group:Vegetables:onions:0"},{text:"1 tsp oregano, dried",done:false,aisle:"staples"}]},
              {name:"",items:[{text:"9 tsp salt",done:false,aisle:"staples"},{text:"1 eggs (medium)",done:false,aisle:"dairy"},{text:"140 g spring onions",done:true,aisle:"produce"}]}],
            version:"v1", recipes:[{name:"Classic lángos",id:77,items:[{text:"100 g milk",done:false}]},{name:"Weekly soup",items:[{text:"1 eggs (medium)",done:false}]}]};
          if (req.action === "search" && req.query === "lang") return {items:[{id:10,title:"Classic lángos",duration:112,source:"catalog"},
            {id:11,title:"Classic lángos",duration:112,source:"shopping"},{id:12,title:"Mango jam",duration:80,source:"catalog"}],total:3,incomplete:["favorite"]};
          if (req.action === "search" && req.query === "Weekly soup") return {items:[{id:5,title:"Weekly soup",source:"planner",duration:30}],total:1};
          if (req.action === "search" && window.unfinished) return {items:[], total:0, pending:{title:"Brot", token:"t"}};
          if (req.action === "search") return {items:[...(req.account === "A" ? [{id:2,title:"Pumpkin soup",source:"shopping",web_url:"https://www.monsieur-cuisine.com/en/recipe/pumpkin-soup",duration:35}] : []),{id:3,title:req.account === "A" ? "Soup" : "Brot",
            status:"private-publish",image:"https://fixture.invalid/photo"}],total:req.account === "A" ? 2 : 1};
          if (req.action === "preview") return {preview:"Soup: mix", token:"frozen"};
          if (req.action === "remove_recipe" || req.action === "clear") return {done:true};
          if (req.type === "call_service" && req.domain === "todo") return {};
          if (req.type === "call_service" && req.service === "copy_shopping_list")
            return {response:{added:3, updated:1, unchanged:2, skipped_staples:2, problems:[{kind:"collision", text:"1 onions"}], dry_run:false}};
          if (req.type === "call_service") return new Promise(resolve => {
            window.sent = () => resolve({response:{started:2,status:"awaiting_confirmation"}});
          });
          throw new Error("Unexpected request");
        }};
      panel.hass = ha;
    }, language);
    };
    const el = id => page.locator("#" + id);
    const at = () => new URL(page.url()).pathname;
    const current = () => page.locator("[data-page][aria-current=page]").getAttribute("data-page");
    const recipes = async () => {
      await page.locator("[data-page=title]").click();
      assert.equal(page.url(), "https://panel.test/mc-recipes");
      assert.equal(await current(), "title");
      assert.equal(await el("find").isVisible(), true);
      assert.equal(await el("groups").isVisible(), false);
      assert.equal(await el("days").isVisible(), false);
    };
    // A direct visit and a reload of either sub-view, each reached from an unrelated page.
    for (const view of ["shopping", "planner"]) {
      await page.goto("https://panel.test/overview");
      await page.goto("https://panel.test/mc-recipes/" + view);
      await boot();
      await el("account").selectOption("A");
      assert.equal(await current(), view);
      assert.equal(await el("find").isVisible(), false);
      await page.reload();
      await boot();
      await el("account").selectOption("A");
      assert.equal(at(), "/mc-recipes/" + view);
      assert.equal(await current(), view);
      await recipes();
      assert.equal(await el("items").getByRole("button").count(), 4);
      await page.goBack();
      await page.locator(`[data-page=${view}][aria-current=page]`).waitFor();
      assert.equal(at(), "/mc-recipes/" + view);
      await page.goBack();
      assert.equal(at(), "/overview");
    }
    await page.goto("https://panel.test/mc-recipes/unknown");
    await boot();
    assert.equal(page.url(), "https://panel.test/mc-recipes");
    assert.equal(await el("content").isVisible(), false);
    await el("account").selectOption("A");
    // Start view: this week's plan first, then the own recipes, each under its heading.
    assert.deepEqual(await el("items").locator(".similar").allTextContents(), language === "de" ? ["Diese Woche", "Meine Rezepte"] : ["This week", "My recipes"]);
    assert.equal(await el("items").locator("button[aria-pressed]").first().locator("strong").textContent(), "Weekly soup");
    assert.equal(await el("count").textContent(), "");
    assert.equal(await el("items").locator("button[aria-pressed]").nth(3).locator("img").getAttribute("src"), "https://fixture.invalid/photo");
    assert.match(await el("items").locator("button[aria-pressed]").nth(2).locator("small").textContent(), /35 min/);
    await el("query").fill("soup");
    await el("find").getByRole("button").click();
    await el("items").locator("button[aria-pressed]").first().click();
    assert.equal(await el("web").getAttribute("target"), "_blank");
    assert.equal(await el("web").getAttribute("href"), "https://www.monsieur-cuisine.com/en/recipe/pumpkin-soup");
    assert.equal(await page.locator("[aria-pressed=true] + #actions").isVisible(), true);
    await el("items").locator("button[aria-pressed]").nth(1).click();
    assert.equal(await el("open").isDisabled(), true);
    await page.locator("[data-page=shopping]").click();
    await el("groups").getByText("540 g onions", {exact:false}).waitFor();
    // Aisles in shopping order; staples and bought items stay folded at the end.
    const aisles = await page.evaluate(() => Array.from(panel.shadowRoot.querySelectorAll("#groups details"),
      d => [d.querySelector("summary").textContent, d.open]));
    assert.deepEqual(aisles.map(([name, open]) => [name.replace(/ \(\d+\)$/, ""), open]), language === "de"
      ? [["Obst & Gemüse", true], ["Milchprodukte & Eier", true], ["Vermutlich vorhanden", false], ["Erledigt", false]]
      : [["Fruit & vegetables", true], ["Dairy & eggs", true], ["Probably at home", false], ["Done", false]]);
    assert.match(aisles[2][0], /\(2\)$/);
    // Copy to a household to-do list: only lists that can take descriptions are offered, the result is reported.
    assert.deepEqual(await el("copyTarget").locator("option").allTextContents(), ["Household"]);
    await el("copyStaples").check();
    await el("copy").click();
    await page.waitForFunction(() => !panel.busy);
    const copy = await page.evaluate(() => calls.filter(req => req.service === "copy_shopping_list").at(-1).service_data);
    assert.deepEqual(copy, {config_entry_id:"A", target:"todo.household", include_staples:true});
    assert.match(await el("message").textContent(), language === "de" ? /^3 neu · 1 aktualisiert · 2 schon vorhanden · 1 zu prüfen: 1 onions$/ : /^3 added · 1 updated · 2 already there · 1 need checking: 1 onions$/);
    // Ticking a line writes back through the integration's to-do entity; lines without a uid stay plain.
    await el("groups").locator("li.tickable input").first().click();
    await page.waitForFunction(() => !panel.busy);
    assert.deepEqual(await page.evaluate(() => calls.filter(req => req.domain === "todo").at(-1).service_data),
      {entity_id:"todo.monsieur_cuisine_list", item:"group:Vegetables:onions:0", status:"completed"});
    assert.equal(await el("groups").locator("li.tickable").count(), 1);
    // Clearing needs a second tap and sends nothing on the first.
    await el("clearList").click();
    assert.equal(await page.evaluate(() => calls.filter(req => req.action === "clear").length), 0);
    await el("clearList").click();
    await page.waitForFunction(() => !panel.busy);
    assert.equal(await page.evaluate(() => calls.filter(req => req.action === "clear").length), 1);
    assert.equal(await page.evaluate(() => calls.filter(req => req.action === "clear")[0].version), "v1");
    await el("group").selectOption("recipes");
    await el("groups").getByText("Classic lángos").waitFor();
    assert.equal(at(), "/mc-recipes/shopping");
    const remove = el("groups").locator("button.remove");
    assert.equal(await remove.count(), 1);
    await remove.click(); await remove.click();
    await page.waitForFunction(() => !panel.busy);
    assert.deepEqual(await page.evaluate(() => { const r = calls.filter(req => req.action === "remove_recipe").at(-1); return [r.account, r.recipe_item]; }), ["A", 77]);
    await page.locator("[data-page=planner]").click();
    await el("days").getByText(/Weekly soup/).waitFor();
    assert.equal(at(), "/mc-recipes/planner");
    // Today's dish with picture, start time for 19:00 and its ingredients from the shopping list.
    assert.match(await el("today").textContent(), language === "de" ? /Start um 18:30/ : /Start at 6:30\sPM/);
    // The ready-time choice shows the same clock format as the start time, in every browser.
    const ready = el("today").locator("select");
    assert.match(await ready.locator("option:checked").textContent(), language === "de" ? /^19:00$/ : /^7:00\sPM$/);
    await ready.selectOption("20:00");
    assert.match(await el("today").textContent(), language === "de" ? /Start um 19:30/ : /Start at 7:30\sPM/);
    // The day card's start time follows the same choice.
    assert.match(await el("days").locator(".day.today .start-time").textContent(), language === "de" ? /Start um 19:30/ : /Start at 7:30\sPM/);
    await ready.selectOption("19:00");
    assert.equal(await el("today").locator("img").getAttribute("src"), "https://fixture.invalid/soup");
    assert.match(await el("today").locator("summary").textContent(), /\(1\/1\)/);
    // Today's day card stays short; the large card above carries picture, buttons and ingredients.
    // Only the first dish of today is in the large card; a second dish keeps its own button.
    assert.equal(await el("days").locator(".day.today details").count(), 0);
    assert.match(await el("days").locator(".day.today .start-time").textContent(), language === "de" ? /Start um 18:30/ : /Start at 6:30\sPM/);
    assert.equal(await el("days").locator(".day.today button").count(), 1);
    // Main actions answer a hover with a visible change.
    const pick = el("today").locator("button.pick"), before = await pick.evaluate(b => getComputedStyle(b).backgroundColor);
    const plain = el("today").locator("a.button");
    await plain.hover();
    const neutral = await plain.evaluate(a => getComputedStyle(a).backgroundColor);
    await pick.hover();
    const hovered = await pick.evaluate(b => getComputedStyle(b).backgroundColor);
    assert.notEqual(hovered, before);
    assert.notEqual(hovered, neutral, "the main action keeps its accent colour on hover");
    assert.equal(await page.evaluate(() => getComputedStyle(panel.shadowRoot.querySelector("#today small")).fontSize), "15px");
    assert.match(await el("planHead").textContent(), /^2 (dishes|Gerichte) ·/);
    await recipes();
    assert.equal(await el("query").inputValue(), "soup");
    assert.equal(await el("items").locator("[aria-pressed=true] strong").textContent(), "Soup");
    // The browser's own Back button walks the visited views. The Recipes tab leads back to the search.
    await page.goBack();
    await el("days").getByText(/Weekly soup/).waitFor();
    assert.equal(await current(), "planner");
    await page.goBack();
    await el("groups").getByText("Classic lángos").waitFor();
    assert.equal(at(), "/mc-recipes/shopping");
    assert.equal(await el("group").inputValue(), "recipes");
    await recipes();
    assert.equal(await el("query").inputValue(), "soup");
    assert.equal(await el("items").locator("[aria-pressed=true] strong").textContent(), "Soup");
    for (const width of [360,390,768,1280,1440]) {
      await page.setViewportSize({width,height:800});
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true);
    }
    await el("device").selectOption("one");
    assert.equal(await el("kitchen").locator("#step").textContent(), language === "de" ? "Schritt 3 von 7" : "Step 3 of 7");
    assert.match(await el("kitchen").locator("#timer").textContent(), /1:05/);
    await page.evaluate(() => {
      ha.states["sensor.cook_one"] = {state:"running",attributes:{elapsed_seconds:12}};
      panel.hass = ha;
    });
    assert.equal(await el("kitchen").locator("#timer").textContent(), language === "de" ? "Verstrichen 0:12" : "Elapsed 0:12");
    await page.evaluate(() => {
      ha.states["sensor.cook_one"] = {state:"unavailable",attributes:{}};
      ha.states["binary_sensor.cloud_one"] = {state:"off",attributes:{last_usable_at:"2026-08-15T11:30:00Z"}};
      panel.hass = ha;
    });
    assert.equal(await el("kitchen").locator("#timer").isVisible(), false);
    assert.match(await el("kitchen").locator("#last").textContent(), /Letzte Gerätemeldung|Last device update/);
    const previous = language === "de" ? "Frühere Anfrage" : "Previous request";
    assert.match(await el("status").textContent(), new RegExp(previous));
    await el("open").click();
    assert.equal(await el("open").isDisabled(), true);
    assert.doesNotMatch(await el("status").textContent(), /accepted|bestätigt/i);
    await page.evaluate(() => sent());
    await page.waitForFunction(() => !panel.busy);
    assert.match(await el("status").textContent(), /confirm|bestätigen/i);
    assert.equal(await el("open").isDisabled(), true);
    await page.evaluate(() => {
      ha.states["sensor.one"] = {state:"accepted",attributes:{recipe_id:3,title:"Soup",started:2}};
      panel.hass = ha;
    });
    assert.match(await el("status").textContent(), /accepted|bestätigt/i);
    await el("device").selectOption("two");
    assert.deepEqual(await el("kitchen").evaluate(k => ["h2", "strong"].map(t => getComputedStyle(k.shadowRoot.querySelector(t)).fontSize)), ["16px", "16px"]);
    assert.equal(await el("kitchen").locator("#timer").isVisible(), false);
    assert.equal(await el("status").textContent(), "");
    // Duplicates collapse to one entry, exact title matches come first, no recipe ids on screen.
    await el("query").fill("lang");
    await el("find").getByRole("button").click();
    await el("items").locator(".similar").waitFor();
    assert.equal(await el("items").locator("button[aria-pressed]").count(), 2);
    assert.match(await el("items").locator("small").first().textContent(), language === "de" ? /Einkaufsliste.*2 Varianten/ : /Shopping list.*2 versions/);
    assert.doesNotMatch(await el("items").textContent(), /#\d/);
    // The selected row keeps its accent fill under the pointer.
    const chosen = el("items").locator("button[aria-pressed]").first();
    await chosen.click();
    await page.mouse.move(0, 0);
    const resting = await chosen.evaluate(b => getComputedStyle(b).backgroundColor);
    await chosen.hover();
    assert.equal(await chosen.evaluate(b => getComputedStyle(b).backgroundColor), resting);
    // The refused favourites are reported once per account, not on every search.
    assert.match(await el("count").textContent(), /favourites|Favoriten/);
    await el("find").getByRole("button").click();
    await el("items").locator(".similar").waitFor();
    assert.doesNotMatch(await el("count").textContent(), /favourites|Favoriten/);
    await page.locator("#ownRecipe > summary").click();
    await el("url").fill("https://fixture.invalid/soup");
    await el("import").getByRole("button").click();
    assert.equal(await el("save").isVisible(), true);
    // With private save available, the demoted draft button still answers a hover.
    await page.evaluate(() => { panel.shadowRoot.getElementById("photoTools").hidden = false; panel.shadowRoot.getElementById("privateSave").disabled = false; });
    const draft = el("save"), calm = await draft.evaluate(b => getComputedStyle(b).backgroundColor);
    await draft.hover();
    assert.notEqual(await draft.evaluate(b => getComputedStyle(b).backgroundColor), calm);
    await page.evaluate(() => { panel.shadowRoot.getElementById("privateSave").disabled = true; panel.shadowRoot.getElementById("photoTools").hidden = true; });
    await el("account").selectOption("B");
    assert.equal(await el("device").inputValue(), "two");
    assert.equal(await el("save").isVisible(), false);
    assert.equal(await el("url").inputValue(), "");
    assert.equal(await el("preview").textContent(), "");
    assert.equal(await el("items").locator("strong").last().textContent(), "Brot");
    // Another account gets its own favourites note.
    await el("query").fill("lang");
    await el("find").getByRole("button").click();
    await el("items").locator(".similar").waitFor();
    assert.match(await el("count").textContent(), /favourites|Favoriten/);
    await el("query").fill("");
    // Comparing drafts after an unconfirmed save lists the account's own recipes without the catalogue.
    await page.evaluate(() => { window.unfinished = true; });
    await el("find").getByRole("button").click();
    await el("compare").click();
    await page.waitForFunction(() => !panel.busy);
    const searches = await page.evaluate(() => calls.filter(req => req.action === "search").slice(-2));
    assert.deepEqual(searches.map(req => [req.query, req.include_catalog]), [["", true], ["Brot", false]]);
    // From the plan, the dish opens on the recipe tab, selected for the Smart.
    await page.evaluate(() => { window.unfinished = false; });
    await page.locator("[data-page=planner]").click();
    await el("today").getByRole("button").click();
    await page.waitForFunction(() => !panel.busy);
    assert.equal(await current(), "title");
    assert.equal(await el("items").locator("[aria-pressed=true] strong").textContent(), "Weekly soup");
    // The tab row stays on one line.
    for (const width of [360, 390]) {
      await page.setViewportSize({width,height:800});
      await page.locator("[data-page=planner]").click();
      const rows = await page.evaluate(() => new Set(Array.from(
        panel.shadowRoot.querySelectorAll("#views button"), b => Math.round(b.getBoundingClientRect().top))).size);
      assert.equal(rows, 1);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true);
      await page.locator("[data-page=title]").click();
    }
    await el("account").selectOption("A");
    await page.locator("[data-page=shopping]").click();
    await el("clearList").waitFor();
    // A first tap is bound to its account: switching accounts disarms it.
    await el("clearList").click();
    await el("account").selectOption("B");
    await el("account").selectOption("A");
    await page.locator("[data-page=shopping]").click();
    await el("clearList").click();
    assert.equal(await page.evaluate(() => calls.filter(req => req.action === "clear").length), 1);
    assert.match(await el("clearList").textContent(), /confirm|Bestätigen/);
    const sends = await page.evaluate(() => calls.filter(req => req.type === "call_service" && req.service === "open_recipe_on_smart"));
    assert.deepEqual(sends.map(s => s.service_data), [
      {config_entry_id:"A",device_id:"one",recipe_id:3,connect_if_needed:false}]);
  });
}
