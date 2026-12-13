// Creates the offscreen document that hosts the models. No network, no storage.
async function ensure() {
  try {
    if (await chrome.offscreen.hasDocument?.()) return "exists";
    await chrome.offscreen.createDocument({ url: "offscreen.html", reasons: ["WORKERS"], justification: "Run WASM inference of small local models off the page (bench uses synthetic text only)" });
    return "created";
  } catch (e) { return "error: " + e.message; }
}
self.ensureOffscreen = ensure;
chrome.runtime.onInstalled.addListener(ensure);
chrome.runtime.onStartup.addListener(ensure);
ensure();
