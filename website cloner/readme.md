# 🌐 Full Website Cloner v2.0

Clone any website and host it locally — with all CSS, JS, images, fonts, and pages preserved.

---

## 📦 Requirements

- Node.js v16+ → https://nodejs.org
- npm (comes with Node.js)

---

## 🚀 Setup (one time only)

```bash
npm install
```

---

## 🖥️ Usage

```bash
node clone.js <website-url> [output-folder]
```

### Examples

```bash
# Clone to default folder (cloned-site/)
node clone.js https://example.com

# Clone to a custom folder
node clone.js https://wikipedia.org wiki-clone

# Clone any site
node clone.js https://getbootstrap.com bootstrap-docs
```

---

## 🌍 Host Locally

After cloning, pick any method:

```bash
# Option 1 — serve (recommended, auto-installs)
npx serve ./cloned-site

# Option 2 — Python
cd cloned-site && python3 -m http.server 8080

# Option 3 — Node http-server
npx http-server ./cloned-site -p 8080
```

Then open: **http://localhost:3000** (or 8080)

---

## ⚙️ Configuration (inside clone.js)

| Setting | Default | Description |
|---|---|---|
| `MAX_PAGES` | 200 | Max pages to crawl |
| `MAX_DEPTH` | 4 | How deep to follow links |
| `CONCURRENCY` | 5 | Parallel downloads |
| `REQUEST_DELAY_MS` | 150 | Delay between requests |

---

## ✅ What Gets Cloned

| Item | Status |
|---|---|
| HTML pages (all internal links) | ✅ |
| CSS stylesheets | ✅ |
| JavaScript files | ✅ |
| Images (jpg, png, svg, webp, gif) | ✅ |
| Fonts (woff, woff2, ttf, eot) | ✅ |
| Videos & audio | ✅ |
| Favicons & icons | ✅ |
| Assets referenced inside CSS | ✅ |
| Lazy-loaded images (data-src) | ✅ |
| Srcset / responsive images | ✅ |
| Forms (disabled with notice) | ✅ |

## ❌ What Won't Work (backend)

- Login / authentication
- Search functionality
- Contact forms / submissions
- Dynamic API data
- Database-driven content

---

## 💡 Tips

- For single-page apps (React/Next.js), the home page clones well but deep routes may need Playwright
- Use a smaller `MAX_PAGES` for large sites to save time
- If a site blocks requests, try increasing `REQUEST_DELAY_MS` to 500+
- Always check the site's Terms of Service before cloning

---

## 📁 Output Structure

```
cloned-site/
├── index.html          ← open this!
├── about/
│   └── index.html
├── blog/
│   └── index.html
├── css/
│   └── styles.css
├── js/
│   └── app.js
└── images/
    └── logo.png
```