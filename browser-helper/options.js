import { homeAssistantOrigin } from "./origin.mjs";

const input = document.getElementById("origin");
const status = document.getElementById("status");
const saved = await chrome.storage.local.get("haOrigin");
input.value = saved.haOrigin || "";

document.getElementById("settings").addEventListener("submit", async (event) => {
  event.preventDefault();
  const origin = homeAssistantOrigin(input.value.trim());
  if (!origin) {
    status.textContent = "Enter the root address, including http:// or https://, without a path or query.";
    return;
  }
  await chrome.storage.local.set({ haOrigin: origin });
  input.value = origin;
  status.textContent = "Address saved. Start the sign-in from Home Assistant.";
});
