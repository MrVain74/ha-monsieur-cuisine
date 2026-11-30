import { expectedCallback } from "./origin.mjs";

const SCHEME_PREFIX = "lidl-com.monsieur-cuisine.Companion://login/prod";

function b64urlDecode(s) {
  s = s.replace(/-/g, "+").replace(/_/g, "/");
  while (s.length % 4) s += "=";
  return atob(s);
}

// Both browser events may refer to the same request. Store only request IDs.
const handled = new Set();

async function deliver(schemeUrl, tabId, requestId) {
  const qi = schemeUrl.indexOf("?");
  if (qi < 0 || !Number.isInteger(tabId) || tabId < 0 || schemeUrl.slice(0, qi) !== SCHEME_PREFIX || handled.has(requestId)) return;
  const p = new URLSearchParams(schemeUrl.slice(qi + 1));
  const code = p.get("code");
  const state = p.get("state");
  if (!code || !state) return;
  let callback;
  try {
    callback = JSON.parse(b64urlDecode(state)).cb;
  } catch {
    return;
  }
  const { haOrigin } = await chrome.storage.local.get("haOrigin");
  if (handled.has(requestId)) return;
  if (handled.size >= 128) handled.delete(handled.values().next().value);
  handled.add(requestId);
  const trusted = expectedCallback(haOrigin);
  if (!trusted || callback !== trusted) {
    await chrome.runtime.openOptionsPage();
    return;
  }
  const target = new URL(trusted);
  target.searchParams.set("code", code);
  target.searchParams.set("state", state);
  await chrome.tabs.update(tabId, { url: target.href });
}

// Only inspect top-level redirects from the existing Lidl sign-in host.
chrome.webRequest.onHeadersReceived.addListener(
  (d) => {
    const loc = (d.responseHeaders || []).find(
      (h) => h.name.toLowerCase() === "location"
    );
    if (loc && loc.value && loc.value.indexOf(SCHEME_PREFIX) === 0) {
      void deliver(loc.value, d.tabId, d.requestId);
    }
  },
  { urls: ["https://accounts.lidl.com/*"], types: ["main_frame"] },
  ["responseHeaders"]
);

// Some Chromium versions report the redirect as a separate event.
chrome.webRequest.onBeforeRedirect.addListener(
  (d) => {
    if (d.redirectUrl && d.redirectUrl.indexOf(SCHEME_PREFIX) === 0) {
      void deliver(d.redirectUrl, d.tabId, d.requestId);
    }
  },
  { urls: ["https://accounts.lidl.com/*"], types: ["main_frame"] }
);
