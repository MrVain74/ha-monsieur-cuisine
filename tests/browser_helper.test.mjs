import assert from "node:assert/strict";
import test from "node:test";
import { setImmediate } from "node:timers/promises";
import { readFile } from "node:fs/promises";
import { homeAssistantOrigin, expectedCallback } from "../browser-helper/origin.mjs";

test("an explicit HA origin retains its port and has exactly one callback path", () => {
  assert.equal(homeAssistantOrigin("http://homeassistant.local:8123/"), "http://homeassistant.local:8123");
  assert.equal(homeAssistantOrigin(""), null);
  assert.equal(homeAssistantOrigin("https://ha.example/settings"), null);
  assert.equal(expectedCallback("https://ha.example"), "https://ha.example/api/monsieur_cuisine/callback");
});

test("the two browser events complete one approved sign-in; setup is required first", async () => {
  const manifest = JSON.parse(await readFile(new URL("../browser-helper/manifest.json", import.meta.url)));
  assert.deepEqual(manifest.host_permissions, ["https://accounts.lidl.com/*"]);
  assert.deepEqual(manifest.permissions.sort(), ["storage", "webRequest"]);
  const listeners = {};
  const updates = [];
  let optionsOpened = 0;
  let trusted;
  function register(name) {
    return { addListener(listener, filter) {
      assert.deepEqual(filter, { urls: manifest.host_permissions, types: ["main_frame"] });
      listeners[name] = listener;
    } };
  }
  globalThis.chrome = {
    webRequest: { onHeadersReceived: register("headers"), onBeforeRedirect: register("redirect") },
    storage: { local: { get: async () => ({ haOrigin: trusted }) } },
    tabs: { update: async (tabId, { url }) => updates.push([tabId, new URL(url)]) },
    runtime: { openOptionsPage: async () => { optionsOpened++; } },
  };
  try {
    await import("../browser-helper/background.js");
    const origin = "https://ha.example";
    const state = Buffer.from(JSON.stringify({ cb: expectedCallback(origin) })).toString("base64url");
    const redirectUrl = "lidl-com.monsieur-cuisine.Companion://login/prod?" +
      new URLSearchParams({ code: "synthetic", state });
    const event = { redirectUrl, requestId: "setup", tabId: 7 };
    listeners.redirect(event);
    await setImmediate();
    assert.equal(optionsOpened, 1);
    assert.equal(updates.length, 0);
    trusted = origin;
    event.requestId = "signin";
    listeners.headers({ ...event, responseHeaders: [{ name: "Location", value: redirectUrl }] });
    listeners.redirect(event);
    await setImmediate();
    assert.equal(updates.length, 1);
    assert.equal(updates[0][0], 7);
    assert.equal(updates[0][1].origin + updates[0][1].pathname, expectedCallback(origin));
    assert.equal(updates[0][1].searchParams.get("code"), "synthetic");
  } finally {
    delete globalThis.chrome;
  }
});
