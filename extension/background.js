// The page is read only when the toolbar button is clicked, and its words go only to the
// engine on this computer.
const ENGINE = "http://127.0.0.1:8000";

chrome.action.onClicked.addListener(async ({ id: tabId }) => {
  const target = { tabId };
  try {
    await chrome.scripting.insertCSS({ target, files: ["marks.css"] });
    await chrome.scripting.executeScript({ target, files: ["content.js"] });
  } catch {
    // Chrome's own pages and the Web Store cannot be read.
    chrome.action.setBadgeText({ tabId, text: "–" });
  }
});

chrome.runtime.onMessage.addListener((message, sender, reply) => {
  if (message.type === "badge") {
    chrome.action.setBadgeText({ tabId: sender.tab.id, text: message.text });
    return;
  }
  if (message.type !== "words") return;
  fetch(`${ENGINE}/origin/words`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ words: message.words }),
  })
    .then(async (r) => reply(r.ok ? { results: await r.json() } : { error: `The Verchol engine answered with an error (${r.status}).` }))
    .catch(() => reply({ error: "The Verchol engine isn't running on this computer. Start it, then click the button again." }));
  return true; // the reply comes later
});
