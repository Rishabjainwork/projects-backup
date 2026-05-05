#!/usr/bin/env node

/**
 * ╔══════════════════════════════════════════════╗
 * ║           FULL WEBSITE CLONER v2.0           ║
 * ║  Clones entire site for local hosting        ║
 * ╚══════════════════════════════════════════════╝
 *
 * Usage:
 *   node clone.js <url> [output-folder]
 *
 * Examples:
 *   node clone.js https://example.com
 *   node clone.js https://example.com my-clone
 *
 * Then host it:
 *   npx serve ./cloned-site
 */

const fetch = require('node-fetch');
const cheerio = require('cheerio');
const fs = require('fs');
const path = require('path');
const { URL } = require('url');

// ──────────────────────────────────────────
// CONFIG
// ──────────────────────────────────────────
const TARGET_URL = process.argv[2];
const OUT_DIR = process.argv[3] || 'cloned-site';
const MAX_PAGES = 200;          // max pages to crawl
const MAX_DEPTH = 4;            // max link depth
const CONCURRENCY = 5;          // parallel downloads
const REQUEST_DELAY_MS = 150;   // delay between requests (be polite)

if (!TARGET_URL) {
  console.error('\n❌  Usage: node clone.js <url> [output-folder]');
  console.error('   Example: node clone.js https://example.com my-site\n');
  process.exit(1);
}

// ──────────────────────────────────────────
// HELPERS
// ──────────────────────────────────────────
const sleep = (ms) => new Promise(r => setTimeout(r, ms));

const COLORS = {
  reset: '\x1b[0m',
  green: '\x1b[32m',
  yellow: '\x1b[33m',
  red: '\x1b[31m',
  cyan: '\x1b[36m',
  dim: '\x1b[2m',
  bold: '\x1b[1m',
};
const c = (color, text) => `${COLORS[color]}${text}${COLORS.reset}`;

function log(symbol, msg, color = 'reset') {
  console.log(`${c(color, symbol)}  ${msg}`);
}

function resolveUrl(base, relative) {
  try {
    return new URL(relative, base).href;
  } catch {
    return null;
  }
}

function urlToFilePath(urlStr, baseUrl) {
  try {
    const u = new URL(urlStr);
    const base = new URL(baseUrl);
    let pathname = u.pathname;

    // For pages: map to .html files
    if (!path.extname(pathname) || pathname.endsWith('/')) {
      pathname = pathname.replace(/\/$/, '') + '/index.html';
      if (pathname === '/index.html') pathname = '/index.html';
    }

    return path.join(OUT_DIR, pathname.replace(/^\//, ''));
  } catch {
    return null;
  }
}

function relativeAssetPath(fromFile, assetFile) {
  const fromDir = path.dirname(fromFile);
  return path.relative(fromDir, assetFile).replace(/\\/g, '/');
}

function isInternalUrl(urlStr, baseUrl) {
  try {
    const u = new URL(urlStr);
    const base = new URL(baseUrl);
    return u.hostname === base.hostname;
  } catch {
    return false;
  }
}

function isPageUrl(urlStr) {
  const u = new URL(urlStr);
  const ext = path.extname(u.pathname).toLowerCase();
  // No extension or .html = page; skip known asset types
  return !ext || ext === '.html' || ext === '.htm' || ext === '.php' || ext === '.asp';
}

function isAssetUrl(urlStr) {
  try {
    const u = new URL(urlStr);
    const ext = path.extname(u.pathname).toLowerCase();
    return ['.css', '.js', '.png', '.jpg', '.jpeg', '.gif', '.svg',
            '.webp', '.ico', '.woff', '.woff2', '.ttf', '.eot',
            '.mp4', '.webm', '.pdf', '.json', '.xml', '.map'].includes(ext);
  } catch {
    return false;
  }
}

function sanitizeUrl(urlStr) {
  try {
    const u = new URL(urlStr);
    // Remove fragment, normalize
    u.hash = '';
    return u.href;
  } catch {
    return null;
  }
}

const fetchOpts = {
  headers: {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.5',
    'Accept-Encoding': 'gzip, deflate, br',
    'Cache-Control': 'no-cache',
  },
  timeout: 20000,
};

async function fetchWithRetry(url, retries = 3) {
  for (let i = 0; i < retries; i++) {
    try {
      const res = await fetch(url, fetchOpts);
      return res;
    } catch (e) {
      if (i === retries - 1) throw e;
      await sleep(500 * (i + 1));
    }
  }
}

function ensureDir(filePath) {
  const dir = path.dirname(filePath);
  if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });
}

// ──────────────────────────────────────────
// CSS ASSET EXTRACTOR
// ──────────────────────────────────────────
function extractUrlsFromCss(cssText, cssUrl) {
  const urls = new Set();
  const urlRegex = /url\(['"]?([^'"\)]+)['"]?\)/g;
  const importRegex = /@import\s+['"]([^'"]+)['"]/g;
  let match;
  while ((match = urlRegex.exec(cssText)) !== null) {
    const resolved = resolveUrl(cssUrl, match[1].trim());
    if (resolved) urls.add(resolved);
  }
  while ((match = importRegex.exec(cssText)) !== null) {
    const resolved = resolveUrl(cssUrl, match[1].trim());
    if (resolved) urls.add(resolved);
  }
  return [...urls];
}

// ──────────────────────────────────────────
// REWRITE HTML — make all links relative
// ──────────────────────────────────────────
function rewriteHtml(html, pageUrl, assetMap, pageMap) {
  const $ = cheerio.load(html, { decodeEntities: false });

  function rewrite(el, attr) {
    const val = $(el).attr(attr);
    if (!val || val.startsWith('data:') || val.startsWith('#') || val.startsWith('javascript:')) return;

    const resolved = resolveUrl(pageUrl, val);
    if (!resolved) return;

    const pageFile = pageMap.get(pageUrl) || urlToFilePath(pageUrl, TARGET_URL);
    const mapped = assetMap.get(resolved) || pageMap.get(sanitizeUrl(resolved));

    if (mapped) {
      const rel = relativeAssetPath(pageFile, mapped);
      $(el).attr(attr, rel);
    }
  }

  $('link[href]').each((_, el) => rewrite(el, 'href'));
  $('script[src]').each((_, el) => rewrite(el, 'src'));
  $('img[src]').each((_, el) => rewrite(el, 'src'));
  $('img[data-src]').each((_, el) => rewrite(el, 'data-src'));
  $('source[src]').each((_, el) => rewrite(el, 'src'));
  $('source[srcset]').each((_, el) => {
    const srcset = $(el).attr('srcset');
    if (!srcset) return;
    const rewritten = srcset.split(',').map(part => {
      const [u, descriptor] = part.trim().split(/\s+/);
      const resolved = resolveUrl(pageUrl, u);
      if (!resolved) return part;
      const pageFile = pageMap.get(pageUrl) || urlToFilePath(pageUrl, TARGET_URL);
      const mapped = assetMap.get(resolved);
      if (!mapped) return part;
      const rel = relativeAssetPath(pageFile, mapped);
      return descriptor ? `${rel} ${descriptor}` : rel;
    }).join(', ');
    $(el).attr('srcset', rewritten);
  });
  $('video[src]').each((_, el) => rewrite(el, 'src'));
  $('video[poster]').each((_, el) => rewrite(el, 'poster'));
  $('a[href]').each((_, el) => rewrite(el, 'href'));
  $('form[action]').each((_, el) => {
    // Keep forms but point to '#' to avoid broken submissions
    const action = $(el).attr('action');
    if (action && !action.startsWith('#') && !action.startsWith('javascript:')) {
      $(el).attr('action', '#');
      $(el).attr('onsubmit', 'event.preventDefault(); alert("Backend not available in local clone.");');
    }
  });

  // Inject base-less meta to ensure relative URLs work
  if (!$('base').length) {
    $('head').prepend('<base href="./"/>');
  }

  // Rewrite inline CSS url() references
  $('style').each((_, el) => {
    const css = $(el).html();
    if (!css) return;
    const pageFile = pageMap.get(pageUrl) || urlToFilePath(pageUrl, TARGET_URL);
    const rewritten = css.replace(/url\(['"]?([^'"\)]+)['"]?\)/g, (match, u) => {
      if (u.startsWith('data:')) return match;
      const resolved = resolveUrl(pageUrl, u.trim());
      if (!resolved) return match;
      const mapped = assetMap.get(resolved);
      if (!mapped) return match;
      const rel = relativeAssetPath(pageFile, mapped);
      return `url('${rel}')`;
    });
    $(el).html(rewritten);
  });

  return $.html();
}

// ──────────────────────────────────────────
// REWRITE CSS — make url() references relative
// ──────────────────────────────────────────
function rewriteCss(cssText, cssFile, assetMap) {
  return cssText.replace(/url\(['"]?([^'"\)]+)['"]?\)/g, (match, u) => {
    if (u.startsWith('data:')) return match;
    const cssUrl = cssFile.replace(OUT_DIR + path.sep, '').replace(/\\/g, '/');
    const mapped = assetMap.get(u);
    if (!mapped) return match;
    const rel = relativeAssetPath(cssFile, mapped);
    return `url('${rel}')`;
  });
}

// ──────────────────────────────────────────
// MAIN CLONER
// ──────────────────────────────────────────
async function clone() {
  console.log('\n' + c('bold', '╔══════════════════════════════════╗'));
  console.log(c('bold', '║      WEBSITE CLONER v2.0          ║'));
  console.log(c('bold', '╚══════════════════════════════════╝'));
  console.log(c('cyan', `\n  Target : ${TARGET_URL}`));
  console.log(c('cyan', `  Output : ./${OUT_DIR}`));
  console.log(c('dim', `  Max pages: ${MAX_PAGES}  |  Depth: ${MAX_DEPTH}\n`));

  const baseUrl = TARGET_URL;
  const baseOrigin = new URL(baseUrl).origin;

  // Maps: original URL -> local file path
  const assetMap = new Map(); // asset url -> local file
  const pageMap = new Map();  // page url -> local file

  // Queues
  const pageQueue = [{ url: sanitizeUrl(baseUrl), depth: 0 }];
  const visitedPages = new Set();
  const assetQueue = new Set();
  const visitedAssets = new Set();

  let pageCount = 0;
  let assetCount = 0;
  let errorCount = 0;

  if (!fs.existsSync(OUT_DIR)) fs.mkdirSync(OUT_DIR, { recursive: true });

  // ── PHASE 1: Crawl pages ──
  console.log(c('bold', '► Phase 1: Crawling pages...\n'));

  while (pageQueue.length > 0 && pageCount < MAX_PAGES) {
    const batch = pageQueue.splice(0, CONCURRENCY);

    await Promise.all(batch.map(async ({ url, depth }) => {
      const clean = sanitizeUrl(url);
      if (!clean || visitedPages.has(clean)) return;
      visitedPages.add(clean);

      try {
        await sleep(REQUEST_DELAY_MS);
        const res = await fetchWithRetry(clean);
        if (!res.ok) {
          log('✗', `${res.status} ${clean}`, 'red');
          errorCount++;
          return;
        }

        const contentType = res.headers.get('content-type') || '';
        if (!contentType.includes('text/html')) return;

        const html = await res.text();
        const finalUrl = res.url; // handle redirects

        // Determine output file
        let filePath = urlToFilePath(finalUrl, baseUrl);
        if (!filePath) filePath = path.join(OUT_DIR, 'index.html');
        pageMap.set(sanitizeUrl(finalUrl), filePath);
        if (clean !== sanitizeUrl(finalUrl)) pageMap.set(clean, filePath);

        pageCount++;
        log('✓', `[${pageCount}] ${c('dim', clean)}`, 'green');

        // Parse page for assets and links
        const $ = cheerio.load(html);

        // Collect all assets
        const selectors = [
          ['link[href]', 'href'],
          ['script[src]', 'src'],
          ['img[src]', 'src'],
          ['img[data-src]', 'data-src'],
          ['source[src]', 'src'],
          ['video[src]', 'src'],
          ['video[poster]', 'poster'],
          ['audio[src]', 'src'],
        ];
        for (const [sel, attr] of selectors) {
          $(sel).each((_, el) => {
            const val = $(el).attr(attr);
            if (!val) return;
            const resolved = resolveUrl(finalUrl, val);
            if (resolved) assetQueue.add(resolved);
          });
        }

        // Collect srcset
        $('[srcset]').each((_, el) => {
          const srcset = $(el).attr('srcset') || '';
          srcset.split(',').forEach(part => {
            const u = part.trim().split(/\s+/)[0];
            if (u) {
              const resolved = resolveUrl(finalUrl, u);
              if (resolved) assetQueue.add(resolved);
            }
          });
        });

        // Extract URLs from inline styles
        $('[style]').each((_, el) => {
          const style = $(el).attr('style') || '';
          const urlMatches = style.match(/url\(['"]?([^'"\)]+)['"]?\)/g) || [];
          urlMatches.forEach(m => {
            const u = m.replace(/url\(['"]?/, '').replace(/['"]?\)$/, '');
            const resolved = resolveUrl(finalUrl, u);
            if (resolved) assetQueue.add(resolved);
          });
        });

        // Store raw html for later rewriting
        pageMap.set('__html__' + sanitizeUrl(finalUrl), html);

        // Discover internal page links
        if (depth < MAX_DEPTH) {
          $('a[href]').each((_, el) => {
            const href = $(el).attr('href');
            if (!href || href.startsWith('#') || href.startsWith('mailto:') ||
                href.startsWith('tel:') || href.startsWith('javascript:')) return;
            const resolved = resolveUrl(finalUrl, href);
            if (!resolved) return;
            const clean2 = sanitizeUrl(resolved);
            if (!clean2) return;
            if (!isInternalUrl(clean2, baseUrl)) return;
            if (visitedPages.has(clean2)) return;
            if (!isPageUrl(clean2) && isAssetUrl(clean2)) {
              assetQueue.add(clean2);
              return;
            }
            pageQueue.push({ url: clean2, depth: depth + 1 });
          });
        }

      } catch (e) {
        log('✗', `Error: ${clean} — ${e.message}`, 'red');
        errorCount++;
      }
    }));
  }

  console.log(c('dim', `\n  Crawled ${pageCount} pages\n`));

  // ── PHASE 2: Download assets ──
  console.log(c('bold', '► Phase 2: Downloading assets...\n'));

  const allAssets = [...assetQueue];
  const cssUrls = [];

  // Download in batches
  for (let i = 0; i < allAssets.length; i += CONCURRENCY) {
    const batch = allAssets.slice(i, i + CONCURRENCY);
    await Promise.all(batch.map(async (assetUrl) => {
      if (visitedAssets.has(assetUrl)) return;
      visitedAssets.add(assetUrl);

      try {
        const u = new URL(assetUrl);
        let localPath = path.join(OUT_DIR, u.pathname.replace(/^\//, ''));

        // Handle query strings in asset URLs (e.g. font?v=2)
        if (u.search) {
          const ext = path.extname(u.pathname);
          const base2 = localPath.replace(ext, '');
          const hash = Buffer.from(u.search).toString('base64').slice(0, 8).replace(/[^a-z0-9]/gi, '');
          localPath = base2 + '_' + hash + ext;
        }

        if (!localPath || localPath === OUT_DIR + path.sep) return;

        await sleep(REQUEST_DELAY_MS);
        const res = await fetchWithRetry(assetUrl);
        if (!res.ok) {
          errorCount++;
          return;
        }

        ensureDir(localPath);
        const buffer = await res.buffer();
        fs.writeFileSync(localPath, buffer);
        assetMap.set(assetUrl, localPath);
        assetCount++;

        const ext = path.extname(u.pathname).toLowerCase();
        if (ext === '.css') cssUrls.push({ url: assetUrl, file: localPath });

        log('↓', `${c('dim', path.basename(localPath))}`, 'cyan');
      } catch (e) {
        errorCount++;
      }
    }));
  }

  // ── PHASE 2b: Extract assets FROM css files ──
  for (const { url: cssUrl, file: cssFile } of cssUrls) {
    try {
      const cssText = fs.readFileSync(cssFile, 'utf-8');
      const nested = extractUrlsFromCss(cssText, cssUrl);
      for (const nestedUrl of nested) {
        if (visitedAssets.has(nestedUrl)) continue;
        visitedAssets.add(nestedUrl);
        try {
          const u = new URL(nestedUrl);
          const localPath = path.join(OUT_DIR, u.pathname.replace(/^\//, ''));
          if (!fs.existsSync(localPath)) {
            await sleep(REQUEST_DELAY_MS);
            const res = await fetchWithRetry(nestedUrl);
            if (!res.ok) continue;
            ensureDir(localPath);
            const buf = await res.buffer();
            fs.writeFileSync(localPath, buf);
            assetCount++;
            log('↓', `${c('dim', '[css-ref] ' + path.basename(localPath))}`, 'cyan');
          }
          assetMap.set(nestedUrl, localPath);
        } catch {}
      }
    } catch {}
  }

  console.log(c('dim', `\n  Downloaded ${assetCount} assets\n`));

  // ── PHASE 3: Rewrite and save HTML pages ──
  console.log(c('bold', '► Phase 3: Rewriting links and saving pages...\n'));

  for (const [key, localPath] of pageMap.entries()) {
    if (key.startsWith('__html__')) continue;
    const rawHtml = pageMap.get('__html__' + key);
    if (!rawHtml) continue;

    try {
      ensureDir(localPath);
      const rewritten = rewriteHtml(rawHtml, key, assetMap, pageMap);
      fs.writeFileSync(localPath, rewritten, 'utf-8');
      log('✎', `Saved: ${c('dim', localPath)}`, 'yellow');
    } catch (e) {
      log('✗', `Rewrite failed: ${localPath} — ${e.message}`, 'red');
      errorCount++;
    }
  }

  // ── PHASE 4: Rewrite CSS files ──
  for (const { url: cssUrl, file: cssFile } of cssUrls) {
    try {
      const cssText = fs.readFileSync(cssFile, 'utf-8');
      const rewritten = rewriteCss(cssText, cssFile, assetMap);
      fs.writeFileSync(cssFile, rewritten, 'utf-8');
    } catch {}
  }

  // ── DONE ──
  console.log('\n' + c('bold', '╔══════════════════════════════════╗'));
  console.log(c('bold', '║           CLONE COMPLETE!          ║'));
  console.log(c('bold', '╚══════════════════════════════════╝'));
  console.log(c('green', `\n  ✓ Pages saved    : ${pageCount}`));
  console.log(c('green', `  ✓ Assets saved   : ${assetCount}`));
  if (errorCount > 0) console.log(c('yellow', `  ⚠ Errors skipped : ${errorCount}`));
  console.log(c('cyan', `\n  Output folder: ./${OUT_DIR}/`));
  console.log(c('bold', '\n  ► To host locally, run ONE of:'));
  console.log(c('dim', `    npx serve ./${OUT_DIR}`));
  console.log(c('dim', `    cd ${OUT_DIR} && python3 -m http.server 8080`));
  console.log(c('dim', `    cd ${OUT_DIR} && npx http-server\n`));
}

clone().catch(err => {
  console.error(c('red', '\n❌ Fatal error: ' + err.message));
  process.exit(1);
});
