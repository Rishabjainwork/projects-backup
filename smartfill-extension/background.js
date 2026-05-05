// SmartFill Background Service Worker

chrome.runtime.onInstalled.addListener(() => {
  console.log('SmartFill installed');
});

// Listen for messages from content scripts or popup
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.type === 'GET_USER_DATA') {
    chrome.storage.local.get('smartfill_profile', (result) => {
      sendResponse({ profile: result.smartfill_profile || null });
    });
    return true; // async
  }

  if (message.type === 'SAVE_USER_DATA') {
    chrome.storage.local.set({ smartfill_profile: message.profile }, () => {
      sendResponse({ success: true });
    });
    return true;
  }

  if (message.type === 'FILL_FORMS') {
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      if (tabs[0]) {
        chrome.scripting.executeScript({
          target: { tabId: tabs[0].id },
          func: triggerFill,
          args: [message.profile]
        });
      }
    });
    sendResponse({ success: true });
    return true;
  }
});

// Injected function to trigger fill from popup button
function triggerFill(profile) {
  window.postMessage({ type: 'SMARTFILL_TRIGGER', profile }, '*');
}
