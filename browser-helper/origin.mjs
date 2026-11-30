/** The user chooses a single Home Assistant origin, including its port. */
export function homeAssistantOrigin(value) {
  try {
    const url = new URL(value);
    if (!["https:", "http:"].includes(url.protocol) || url.username || url.password ||
        url.pathname !== "/" || url.search || url.hash) return null;
    return url.origin;
  } catch {
    return null;
  }
}

export function expectedCallback(origin) {
  const trusted = homeAssistantOrigin(origin);
  return trusted ? trusted + "/api/monsieur_cuisine/callback" : null;
}
