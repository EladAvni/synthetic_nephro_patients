// Service worker. It keeps NO patient data: it arms an EMR origin, and relays messages from frames to the top page of the same tab.
// Arming = the doctor clicked the toolbar button on that site and allowed it. After that the content script runs on that origin by itself,
// so a saved path can read the next patient without a click. Without the permission, the click still works once on the open tab (activeTab).
async function arm(tab) {
  const u = new URL(tab.url), origin = u.origin, origins = [`${u.protocol}//${u.hostname}/*`], id = 'lib:' + origin;   // match patterns ignore the port
  try {
    const ok = (await chrome.permissions.contains({ origins })) || (await chrome.permissions.request({ origins }));
    if (ok) {
      await chrome.scripting.unregisterContentScripts({ ids: [id] }).catch(() => {});
      await chrome.scripting.registerContentScripts([{ id, matches: origins, js: ['content.js'], allFrames: true, runAt: 'document_idle', persistAcrossSessions: true }]);
    }
  } catch { /* not granted: this one click still works through activeTab */ }
  await chrome.scripting.executeScript({ target: { tabId: tab.id, allFrames: true }, files: ['content.js'] });
  await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: () => globalThis.__libApi && globalThis.__libApi.click() });
}
chrome.action.onClicked.addListener((tab) => { if (tab && tab.url) arm(tab); });
globalThis.librarianClick = async (tabId) => arm(await chrome.tabs.get(tabId));   // the test harness presses the button through this

chrome.runtime.onMessage.addListener((msg, sender) => {
  if (!msg || !msg.__lib || !sender.tab) return;
  if (msg.t === 'rescan-all') chrome.tabs.sendMessage(sender.tab.id, { __lib: 1, t: 'rescan' }).catch(() => {});
  else if (sender.frameId !== 0) chrome.tabs.sendMessage(sender.tab.id, msg, { frameId: 0 }).catch(() => {});
});
