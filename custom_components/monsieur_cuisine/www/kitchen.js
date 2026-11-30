const states = {
  prepare: ["Preparing", "Vorbereiten"], start: ["Started", "Gestartet"],
  running: ["Running", "Läuft"], pause: ["Paused", "Pausiert"],
  weighing: ["Weighing", "Wiegen"], preheating: ["Preheating", "Vorheizen"],
  step_done: ["Step finished", "Schritt fertig"], step_stop: ["Step stopped", "Schritt gestoppt"],
  stop: ["Stopped", "Gestoppt"], recipe_stop: ["Recipe stopped", "Rezept gestoppt"],
  finished: ["Cooking finished", "Kochvorgang beendet"],
};

function formatDuration(seconds) {
  const value = Math.floor(seconds);
  return Math.floor(value / 60) + ":" + String(value % 60).padStart(2, "0");
}

class McKitchenView extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode: "open"});
    this.shadowRoot.innerHTML = `
      <style>
        :host{display:block;overflow-wrap:anywhere}
        section{background:var(--card-background-color);padding:16px;border-radius:12px;margin:12px 0}
        h2{font-size:1.15rem;margin:0 0 8px} strong,p{display:block;margin:6px 0}
        small{color:var(--secondary-text-color);font-size:15px} nav{display:flex;flex-wrap:wrap;gap:4px 20px}
        a{display:inline-flex;align-items:center;min-height:44px;color:var(--primary-text-color)}
        [hidden]{display:none}
        section.idle{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 12px;padding:10px 16px}
        section.idle h2,section.idle strong{margin:0;font-size:16px}
      </style>
      <section hidden><h2></h2><strong></strong><p id="recipe"></p><p id="step"></p>
      <p id="instruction"></p><p id="timer"></p><small id="last"></small></section>
`;
  }

  set view({hass, entity, diagnostic}) {
    const state = hass.states[entity];
    const lastDeviceUpdate = state?.attributes?.last_usable_at || hass.states[diagnostic]?.attributes?.last_usable_at;
    const language = hass.language || "en";
    const timeZone = hass.config?.time_zone;
    if (this.previous && this.previous.state === state && this.previous.entity === entity &&
        this.previous.language === language && this.previous.timeZone === timeZone &&
        this.previous.lastDeviceUpdate === lastDeviceUpdate) return;
    this.previous = {state, entity, language, timeZone, lastDeviceUpdate};
    const de = language.startsWith("de");
    const root = this.shadowRoot;
    root.querySelector("section").hidden = !entity;
    if (!entity) return;

    root.querySelector("h2").textContent = de ? "Küchenstatus" : "Kitchen status";
    const available = state && state.state !== "unavailable";
    const attrs = available ? state.attributes || {} : {};
    root.querySelector("strong").textContent = states[state?.state]?.[de ? 1 : 0] ||
      (de ? "Kein aktueller Kochstatus" : "No current cooking status");
    const show = (id, value) => {
      const element = root.getElementById(id);
      element.hidden = !value;
      element.textContent = value || "";
    };
    show("recipe", attrs.recipe);
    const total = attrs.steps != null ? (de ? " von " : " of ") + attrs.steps : "";
    show("step", attrs.step != null ? (de ? "Schritt " : "Step ") + attrs.step + total : "");
    show("instruction", attrs.instruction);
    let timer = "";
    if (Number.isFinite(attrs.remaining_seconds) && attrs.remaining_seconds >= 0) {
      timer = (de ? "Restzeit " : "Remaining ") + formatDuration(attrs.remaining_seconds);
    } else if (Number.isFinite(attrs.elapsed_seconds) && attrs.elapsed_seconds >= 0) {
      timer = (de ? "Verstrichen " : "Elapsed ") + formatDuration(attrs.elapsed_seconds);
    }
    show("timer", timer);
    const timestamp = Date.parse(lastDeviceUpdate);
    const last = Number.isFinite(timestamp) ? new Intl.DateTimeFormat(language, {
      dateStyle:"short", timeStyle:"medium", timeZone,
    }).format(timestamp) : "";
    show("last", last && (de ? "Letzte Gerätemeldung " : "Last device update ") + last);
    // Without a cooking state the status stays one compact line above the recipes.
    root.querySelector("section").classList.toggle("idle", !states[state?.state] && !attrs.recipe && !timer);
  }
}

if (!customElements.get("mc-kitchen-view")) customElements.define("mc-kitchen-view", McKitchenView);
