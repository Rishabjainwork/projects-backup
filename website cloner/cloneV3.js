#!/usr/bin/env node

const fs = require('fs');
const path = require('path');
const Database = require('better-sqlite3');
const { chromium } = require('playwright');
const cheerio = require('cheerio');
const { URL } = require('url');
const fetch = require('node-fetch');

// ──────────────────────────────────────────
// CONFIG
// ──────────────────────────────────────────
const TARGET_URL = process.argv[2];
const OUT_DIR = process.argv[3] || 'cloned-site';

const MAX_DEPTH = 3;
const CONCURRENCY = 3;
const DELAY = 300;
const DB_FILE = 'scraper.db';

if (!TARGET_URL) {
  console.log("Usage: node clone.js <url> [output-folder]");
  process.exit(1);
}

const baseUrl = new URL(TARGET_URL);
const rootDomain = baseUrl.hostname.replace(/^www\./, '');

if (!fs.existsSync(OUT_DIR)) fs.mkdirSync(OUT_DIR, { recursive: true });

// ──────────────────────────────────────────
// DATABASE (SAFE QUEUE)
// ──────────────────────────────────────────
const db = new Database(DB_FILE);

db.exec(`
CREATE TABLE IF NOT EXISTS pages (
  url TEXT PRIMARY KEY,
  depth INTEGER,
  status TEXT,
  local_path TEXT
)
`);

const insertPage = db.prepare(`INSERT OR IGNORE INTO pages VALUES (?, ?, 'pending', NULL)`);

const getNextPage = db.prepare(`
UPDATE pages SET status='processing'
WHERE url = (
  SELECT url FROM pages WHERE status='pending' LIMIT 1
)
RETURNING url, depth
`);

const updateStatus = db.prepare(`UPDATE pages SET status=?, local_path=? WHERE url=?`);

insertPage.run(normalizeUrl(baseUrl.href), 0);

// ──────────────────────────────────────────
// HELPERS
// ──────────────────────────────────────────
function normalizeUrl(urlStr) {
  try {
    const u = new URL(urlStr);
    u.hash = '';
    u.search = '';
    u.pathname = u.pathname.replace(/\/$/, '');
    return u.href;
  } catch {
    return null;
  }
}

function isInternal(urlStr) {
  try {
    const u = new URL(urlStr);
    return u.hostname === baseUrl.hostname || u.hostname.endsWith('.' + rootDomain);
  } catch {
    return false;
  }
}

function getLocalPagePath(urlStr) {
  const u = new URL(urlStr);
  let pathname = u.pathname;

  if (!path.extname(pathname)) pathname += '/index.html';

  return path.join(OUT_DIR, pathname.replace(/^\//, ''));
}

function getLocalAssetPath(urlStr) {
  try {
    const u = new URL(urlStr);
    let pathname = u.pathname;

    if (!path.extname(pathname)) pathname += '.bin';

    return path.join(OUT_DIR, 'assets', u.hostname, pathname);
  } catch {
    return null;
  }
}

function sleep(ms) {
  return new Promise(r => setTimeout(r, ms));
}

// Fetch and parse sitemap.xml for URLs
async function fetchSitemapUrls() {
  try {
    const sitemapUrl = new URL('/sitemap.xml', baseUrl.origin).href;
    console.log('🔍 Fetching sitemap:', sitemapUrl);

    const res = await fetch(sitemapUrl);
    const xml = await res.text();

    const matches = [...xml.matchAll(/<loc>(.*?)<\/loc>/g)];
    const urls = matches.map(m => normalizeUrl(m[1])).filter(Boolean);

    console.log(`📄 Found ${urls.length} URLs in sitemap`);
    return urls;
  } catch (err) {
    console.log('⚠️ No sitemap found or failed to fetch');
    return [];
  }
}

// ──────────────────────────────────────────
// REWRITE HTML (CRITICAL)
// ──────────────────────────────────────────
function rewriteHtml(html, pageUrl, assetMap) {
  const $ = cheerio.load(html);

  const attrs = ['src', 'href'];

  $('[src], [href]').each((_, el) => {
    for (const attr of attrs) {
      let val = $(el).attr(attr);
      if (!val) continue;

      try {
        const abs = new URL(val, pageUrl).href;
        if (assetMap.has(abs)) {
          const local = assetMap.get(abs);
          const relative = path.relative(
            path.dirname(getLocalPagePath(pageUrl)),
            local
          );
          $(el).attr(attr, relative);
        }
      } catch {}
    }
  });

  return $.html();
}

// ──────────────────────────────────────────
// WORKER
// ──────────────────────────────────────────
async function worker(browser) {
  const context = await browser.newContext();
  const page = await context.newPage();

  while (true) {
    const job = getNextPage.get();
    if (!job) break;

    const url = job.url;
    const depth = job.depth;

    const assetMap = new Map();

    try {
      console.log(`[${depth}] ${url}`);

      await context.route('**/*', async (route) => {
        const req = route.request();
        const reqUrl = req.url();

        if (['analytics', 'ads', 'doubleclick'].some(x => reqUrl.includes(x))) {
          return route.abort();
        }

        try {
          const res = await route.fetch();
          const buffer = await res.body();

          const localPath = getLocalAssetPath(reqUrl);

          if (localPath) {
            fs.mkdirSync(path.dirname(localPath), { recursive: true });
            fs.writeFileSync(localPath, buffer);
            assetMap.set(reqUrl, localPath);
          }

          await route.fulfill({
            body: buffer,
            headers: res.headers()
          });

        } catch {
          route.continue();
        }
      });

      await page.goto(url, { waitUntil: 'networkidle', timeout: 30000 });
      await page.waitForTimeout(1000);

      // Extract links
      if (depth < MAX_DEPTH) {
        const links = await page.$$eval('a', as => as.map(a => a.href));

        for (let link of links) {
          link = normalizeUrl(link);
          if (link && isInternal(link)) {
            insertPage.run(link, depth + 1);
          }
        }
      }

      let html = await page.content();
      html = rewriteHtml(html, url, assetMap);

      const localPath = getLocalPagePath(url);
      fs.mkdirSync(path.dirname(localPath), { recursive: true });
      fs.writeFileSync(localPath, html, 'utf-8');

      updateStatus.run('completed', localPath, url);

      await sleep(DELAY);

    } catch (err) {
      console.log("❌", err.message);
      updateStatus.run('failed', null, url);
    }
  }

  await context.close();
}

// ──────────────────────────────────────────
// RUNNER
// ──────────────────────────────────────────
(async () => {
  console.log("🚀 Starting high-fidelity cloner...");

  const sitemapUrls = await fetchSitemapUrls();
  if (sitemapUrls.length > 0) {
    for (const url of sitemapUrls) {
      if (isInternal(url)) {
        insertPage.run(url, 0);
      }
    }
    console.log(`✅ Seeded ${sitemapUrls.length} URLs from sitemap`);
  }

  const browser = await chromium.launch({ headless: true });

  const workers = [];
  for (let i = 0; i < CONCURRENCY; i++) {
    workers.push(worker(browser));
  }

  await Promise.all(workers);
  await browser.close();

  console.log("✅ Clone complete");
})();