# ✦ SmartFill — Auto Form Filler Chrome Extension

> A smart Chrome extension that stores your personal details and automatically fills forms on any website — exam registrations, ticket bookings, college applications, and more.

---

##  Project Info

| Field | Details |
|---|---|
| **Project Name** | SmartFill – Auto Form Filler |
| **Type** | Chrome Browser Extension |
| **Manifest Version** | Manifest V3 |
| **Technologies** | HTML, CSS, JavaScript |
| **Storage** | Chrome Local Storage API |
| **Submitted By** | Shreya |
| **Purpose** | College Project Submission |

---

##  Table of Contents

- [About the Project](#about-the-project)
- [Features](#features)
- [Project Structure](#project-structure)
- [How It Works](#how-it-works)
- [Installation](#installation)
- [Usage](#usage)
- [Screenshots](#screenshots)
- [Technologies Used](#technologies-used)
- [Future Improvements](#future-improvements)
- [License](#license)

---

##  About the Project

**SmartFill** is a Chrome browser extension built as a college project. The idea behind it is simple — every time we fill an online form (exam registration, bus/train ticket, scholarship application), we have to type the same personal details over and over again.

SmartFill solves this problem by:
1. Letting you save all your personal details once in the extension popup
2. Automatically detecting input fields on any webpage
3. Filling all matching fields instantly — either automatically on page load or with one click

All data is stored **locally on your device** using Chrome's built-in storage API. Nothing is sent to any server.

---

##  Features

-  **Store Personal Details** — Full name, date of birth, gender, email, phone, address, college name, study year, roll number, Aadhar, and more
-  **Auto-Fill on Page Load** — Toggle auto-fill so forms are filled the moment you visit a website
-  **Manual Fill Button** — Click "Fill This Page Now" from the popup to fill anytime
-  **Toast Notifications** — See a live on-screen message showing how many fields were filled
-  **Local Storage Only** — Your data never leaves your device
-  **Export Profile** — Download your saved data as a JSON file
-  **Delete Data** — Wipe all saved data with one click
-  **Beautiful UI** — Dark-themed popup with tabs for Profile, Dashboard, and Settings

---

## 📁 Project Structure

```
smartfill-extension/
│
├── manifest.json       # Extension config — permissions, scripts, metadata
├── background.js       # Service worker — message routing between popup and content
├── content.js          # Injected into web pages — detects and fills form fields
├── popup.html          # Extension popup UI (HTML + CSS)
├── popup.js            # Popup logic — save/load profile, trigger fill
│
└── icons/
    ├── icon16.png      # Toolbar icon (16x16)
    ├── icon48.png      # Extension management icon (48x48)
    └── icon128.png     # Chrome Web Store icon (128x128)
```

---

## ⚙️ How It Works

### Architecture

The extension has three isolated environments that communicate via Chrome's message passing API:

```
┌─────────────┐     sendMessage()     ┌──────────────────┐
│  popup.js   │ ──────────────────►  │  background.js   │
│  (UI layer) │ ◄──────────────────  │  (service worker)│
└─────────────┘     sendResponse()    └────────┬─────────┘
                                               │
                                  executeScript() + postMessage()
                                               │
                                      ┌────────▼─────────┐
                                      │   content.js     │
                                      │  (runs on page)  │
                                      └──────────────────┘
```

### Form Detection Logic

`content.js` scans every `<input>`, `<textarea>`, and `<select>` on the page and checks:
- `name` attribute
- `id` attribute
- `placeholder` text
- `aria-label`
- Associated `<label>` tag text

It normalizes all text (lowercase, strips special characters) and matches against a **field map** of 50+ keyword patterns to identify what each field is asking for.

### React / Angular Compatibility

Modern websites use JavaScript frameworks that use "controlled" inputs. A simple `input.value = x` doesn't work on them. SmartFill uses the **native HTMLInputElement value setter** from the prototype and fires `input`, `change`, and `keyup` events to force frameworks to recognize the new value.

---

## Installation

> No build tools or npm required. Pure HTML/CSS/JS.

### Step 1 — Clone the Repository

```bash
git clone https://github.com/your-username/smartfill-extension.git
```

### Step 2 — Open Chrome Extensions Page

Open Chrome and navigate to:
```
chrome://extensions
```

### Step 3 — Enable Developer Mode

Toggle **Developer Mode** ON (top-right corner of the extensions page).

### Step 4 — Load the Extension

Click **"Load unpacked"** → Select the `smartfill-extension` folder from the cloned repo.

### Step 5 — Pin the Extension

Click the  puzzle icon in Chrome's toolbar → click the pin next to **SmartFill**.

---

##  Usage

### Saving Your Profile

1. Click the **✦ SmartFill** icon in the toolbar
2. Go to the **Profile** tab
3. Fill in all your personal details
4. Click **Save Profile**

### Auto-Filling Forms

**Option A — Auto-fill (recommended):**
1. Go to **Settings** tab in the popup
2. Toggle **"Auto-fill on page load"** to ON
3. Visit any form page — fields will fill automatically within ~1 second

**Option B — Manual fill:**
1. Visit any page with a form
2. Open the SmartFill popup
3. Go to **Dashboard** tab
4. Click **⚡ Fill This Page Now**

### Exporting / Deleting Data

- **Export:** Settings → Export JSON (downloads your profile as a `.json` file)
- **Delete:** Settings → Delete All Data

---

##  Screenshots

> *(Add screenshots of your popup UI here after taking them)*

| Profile Tab | Dashboard Tab | Settings Tab |
|---|---|---|
| ![Profile](screenshots/profile.png) | ![Dashboard](screenshots/dashboard.png) | ![Settings](screenshots/settings.png) |

---

##  Technologies Used

| Technology | Usage |
|---|---|
| **HTML5** | Popup UI structure |
| **CSS3** | Styling — dark theme, animations, layout |
| **Vanilla JavaScript (ES6+)** | All extension logic |
| **Chrome Extensions API (MV3)** | Storage, scripting, tabs, messaging |
| **Chrome Storage Local API** | Persisting user profile data |
| **Chrome Scripting API** | Injecting scripts into active tabs |

---

##  Permissions Explained

| Permission | Why It's Needed |
|---|---|
| `storage` | Save your profile data locally on the device |
| `activeTab` | Know which tab is currently open |
| `scripting` | Inject the fill function into a webpage |
| `tabs` | Query and find the active browser tab |
| `<all_urls>` | Allow content script to run on any website |

> All permissions are used solely for form filling. No data is collected or transmitted.

---

##  Future Improvements

- [ ] Support for multiple profiles (home, college, work)
- [ ] Site-specific blacklist (never auto-fill on banking sites)
- [ ] Profile import from JSON file
- [ ] OTP / password manager integration
- [ ] Firefox / Edge compatibility
- [ ] Keyboard shortcut to trigger fill (`Ctrl+Shift+F`)
- [ ] Form fill history log

---

##  Author

**Shreya**
- College Project — Chrome Extension Development
- Built with HTML, CSS, and JavaScript (no frameworks)

---

##  License

This project is submitted as a college academic project.

```
MIT License — Free to use, modify, and distribute with attribution.
```

---

## Acknowledgements

- [Chrome Extensions Documentation](https://developer.chrome.com/docs/extensions/) — Official Chrome extension API docs
- [MDN Web Docs](https://developer.mozilla.org/) — JavaScript and DOM reference
- Chrome Manifest V3 migration guide

---

> ⭐ If you found this project useful, consider giving it a star on GitHub!
