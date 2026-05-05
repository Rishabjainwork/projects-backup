# ⬡ SiteMirror v2.0
### Clone any website. Host it locally. Looks identical to the original.

---

## 🚀 Quick Start

```bash
# 1. Install dependencies (one time)
npm install

# 2. Launch the GUI
npm start

# 3. Open in browser
http://localhost:4000
```

That's it. Paste a URL, hit **Start Clone**, watch it run live, then **Download ZIP**.

---

## 📸 Features

| Feature | Details |
|---|---|
| 🖥️ **Beautiful GUI** | Dark terminal-style UI with live log output |
| ⚡ **Real-time progress** | WebSocket-powered live updates as each page/asset downloads |
| 📄 **Full page crawl** | Follows all internal links recursively |
| 🎨 **Asset capture** | CSS, JS, images, fonts, videos, favicons |
| 🔗 **Link rewriting** | All paths converted to relative — works offline |
| 📦 **ZIP export** | Download the entire clone as a .zip |
| ⚙️ **Smart controls** | Adjust max pages, depth, request delay |
| 🔄 **Job history** | See all past clones, re-download any |
| 🛑 **Cancel anytime** | Stop a running job mid-crawl |

---

## 🎛️ GUI Controls

| Control | Default | Description |
|---|---|---|
| Max Pages | 100 | Stop after N pages |
| Max Depth | 3 | How deep to follow links |
| Request Delay | 150ms | Pause between requests (be polite!) |
| Download Images | On | Capture all image files |
| Download CSS & Fonts | On | Capture stylesheets and webfonts |
| Download JavaScript | On | Capture JS bundles |
| Rewrite Links | On | Make all paths relative |

---

## 💻 CLI Mode (no GUI)

```bash
node clone.js https://example.com
node clone.js https://example.com my-output-folder
```

---

## 🌍 Host Your Clone

After cloning, pick any method:

```bash
# Recommended
npx serve ./output/example-com_xxxxx

# Python  
cd output/example-com_xxxxx && python3 -m http.server 8080

# Node
npx http-server ./output/example-com_xxxxx
```

---

## 📁 Project Structure

```
sitemirror/
├── server.js          ← Express + WebSocket backend
├── clone.js           ← CLI cloner (standalone)
├── package.json
├── public/
│   └── index.html     ← GUI frontend
└── output/            ← Cloned sites saved here
    └── example-com_abc123/
        ├── index.html
        ├── about/
        ├── css/
        └── images/
```

---

## ⚠️ Limitations

- **Dynamic content** — Pages rendered by APIs (SPAs) may not show live data
- **Auth-protected pages** — Login walls are skipped
- **Backend** — Forms, search, databases don't work in the clone
- **Rate limits** — Some sites block scrapers; increase delay if needed
- Always check a site's Terms of Service before cloning

---

## 🛣️ Roadmap Ideas

- [ ] Playwright mode for JS-rendered SPAs
- [ ] Cookie/session support for authenticated pages
- [ ] Sitemap.xml parsing for smarter crawling
- [ ] Custom user-agent
- [ ] Export to single HTML file
- [ ] Schedule recurring clones
