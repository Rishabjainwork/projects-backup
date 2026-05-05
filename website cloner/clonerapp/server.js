/**
 * SiteMirror — GUI Server
 * Run: node server.js
 * Open: http://localhost:4000
 */

const express = require('express');
const http = require('http');
const WebSocket = require('ws');
const path = require('path');
const fs = require('fs');
const archiver = require('archiver');
const { EventEmitter } = require('events');

const app = express();
const server = http.createServer(app);
const wss = new WebSocket.Server({ server });

app.use(express.json());
app.use(express.static(path.join(__dirname, 'public')));

// ── Active jobs ──────────────────────────────────
const jobs = new Map(); // jobId -> { status, logs, stats, ws }

function broadcast(ws, data) {
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify(data));
  }
}

// ── WebSocket ─────────────────────────────────────
wss.on('connection', (ws) => {
  ws.jobId = null;
  ws.on('message', (msg) => {
    try {
      const data = JSON.parse(msg);
      if (data.type === 'subscribe' && data.jobId) {
        ws.jobId = data.jobId;
        const job = jobs.get(data.jobId);
        if (job) {
          // Replay logs for reconnects
          broadcast(ws, { type: 'replay', logs: job.logs, stats: job.stats, status: job.status });
        }
      }
    } catch {}
  });
});

function getJobWs(jobId) {
  for (const ws of wss.clients) {
    if (ws.jobId === jobId && ws.readyState === WebSocket.OPEN) return ws;
  }
  return null;
}

// ── Clone engine (inline, streaming) ─────────────
const fetch = require('node-fetch');
const cheerio = require('cheerio');
const { URL } = require('url');

const sleep = (ms) => new Promise(r => setTimeout(r, ms));

function resolveUrl(base, relative) {
  try { return new URL(relative, base).href; } catch { return null; }
}

function sanitizeUrl(urlStr) {
  try { const u = new URL(urlStr); u.hash = ''; return u.href; } catch { return null; }
}

function urlToFilePath(urlStr, outDir) {
  try {
    const u = new URL(urlStr);
    let pathname = u.pathname;
    if (!path.extname(pathname) || pathname.endsWith('/')) {
      pathname = pathname.replace(/\/$/, '') + '/index.html';
    }
    if (pathname === '/index.html' || pathname === 'index.html') pathname = '/index.html';
    return path.join(outDir, pathname.replace(/^\//, ''));
  } catch { return null; }
}

function relativeAssetPath(fromFile, assetFile) {
  return path.relative(path.dirname(fromFile), assetFile).replace(/\\/g, '/');
}

function isInternalUrl(urlStr, baseUrl) {
  try {
    return new URL(urlStr).hostname === new URL(baseUrl).hostname;
  } catch { return false; }
}

function isPageUrl(urlStr) {
  try {
    const ext = path.extname(new URL(urlStr).pathname).toLowerCase();
    return !ext || ['.html', '.htm', '.php', '.asp', '.aspx'].includes(ext);
  } catch { return false; }
}

function isAssetUrl(urlStr) {
  try {
    const ext = path.extname(new URL(urlStr).pathname).toLowerCase();
    return ['.css','.js','.png','.jpg','.jpeg','.gif','.svg','.webp','.ico',
            '.woff','.woff2','.ttf','.eot','.mp4','.webm','.pdf','.json','.xml','.map'].includes(ext);
  } catch { return false; }
}

function extractUrlsFromCss(cssText, cssUrl) {
  const urls = new Set();
  const urlRe = /url\(['"]?([^'"\)]+)['"]?\)/g;
  const impRe = /@import\s+['"]([^'"]+)['"]/g;
  let m;
  while ((m = urlRe.exec(cssText)) !== null) { const r = resolveUrl(cssUrl, m[1].trim()); if (r) urls.add(r); }
  while ((m = impRe.exec(cssText)) !== null) { const r = resolveUrl(cssUrl, m[1].trim()); if (r) urls.add(r); }
  return [...urls];
}

function rewriteHtml(html, pageUrl, assetMap, pageMap, outDir) {
  const $ = cheerio.load(html, { decodeEntities: false });
  const pageFile = pageMap.get(pageUrl) || urlToFilePath(pageUrl, outDir);

  function rewrite(el, attr) {
    const val = $(el).attr(attr);
    if (!val || val.startsWith('data:') || val.startsWith('#') || val.startsWith('javascript:') || val.startsWith('mailto:')) return;
    const resolved = resolveUrl(pageUrl, val);
    if (!resolved) return;
    const mapped = assetMap.get(resolved) || pageMap.get(sanitizeUrl(resolved));
    if (mapped && pageFile) $(el).attr(attr, relativeAssetPath(pageFile, mapped));
  }

  $('link[href]').each((_, el) => rewrite(el, 'href'));
  $('script[src]').each((_, el) => rewrite(el, 'src'));
  $('img[src]').each((_, el) => rewrite(el, 'src'));
  $('img[data-src]').each((_, el) => rewrite(el, 'data-src'));
  $('source[src]').each((_, el) => rewrite(el, 'src'));
  $('video[src]').each((_, el) => rewrite(el, 'src'));
  $('video[poster]').each((_, el) => rewrite(el, 'poster'));
  $('a[href]').each((_, el) => rewrite(el, 'href'));

  $('[srcset]').each((_, el) => {
    const srcset = $(el).attr('srcset') || '';
    const rewritten = srcset.split(',').map(part => {
      const [u, desc] = part.trim().split(/\s+/);
      const resolved = resolveUrl(pageUrl, u);
      if (!resolved) return part;
      const mapped = assetMap.get(resolved);
      if (!mapped || !pageFile) return part;
      const rel = relativeAssetPath(pageFile, mapped);
      return desc ? `${rel} ${desc}` : rel;
    }).join(', ');
    $(el).attr('srcset', rewritten);
  });

  $('form[action]').each((_, el) => {
    const action = $(el).attr('action');
    if (action && !action.startsWith('#') && !action.startsWith('javascript:')) {
      $(el).attr('action', '#');
      $(el).attr('onsubmit', 'event.preventDefault();alert("Backend not available in local clone.");return false;');
    }
  });

  $('style').each((_, el) => {
    const css = $(el).html();
    if (!css || !pageFile) return;
    const rewritten = css.replace(/url\(['"]?([^'"\)]+)['"]?\)/g, (match, u) => {
      if (u.startsWith('data:')) return match;
      const resolved = resolveUrl(pageUrl, u.trim());
      if (!resolved) return match;
      const mapped = assetMap.get(resolved);
      if (!mapped) return match;
      return `url('${relativeAssetPath(pageFile, mapped)}')`;
    });
    $(el).html(rewritten);
  });

  if (!$('base').length) $('head').prepend('<base href="./"/>');
  return $.html();
}

function rewriteCss(cssText, cssFile, assetMap) {
  return cssText.replace(/url\(['"]?([^'"\)]+)['"]?\)/g, (match, u) => {
    if (u.startsWith('data:')) return match;
    const mapped = assetMap.get(u);
    if (!mapped) return match;
    return `url('${relativeAssetPath(cssFile, mapped)}')`;
  });
}

const fetchOpts = {
  headers: {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.5',
  },
  timeout: 20000,
};

async function fetchWithRetry(url, retries = 3) {
  for (let i = 0; i < retries; i++) {
    try { return await fetch(url, fetchOpts); } catch (e) {
      if (i === retries - 1) throw e;
      await sleep(500 * (i + 1));
    }
  }
}

async function runClone(jobId, targetUrl, options) {
  const { maxPages = 100, maxDepth = 3, delay = 150, outDir } = options;
  const job = jobs.get(jobId);

  function emit(type, data) {
    const entry = { type, ...data, ts: Date.now() };
    job.logs.push(entry);
    const ws = getJobWs(jobId);
    broadcast(ws, { type: 'log', entry });
  }

  function updateStats(patch) {
    Object.assign(job.stats, patch);
    const ws = getJobWs(jobId);
    broadcast(ws, { type: 'stats', stats: job.stats });
  }

  emit('info', { msg: `Starting clone of ${targetUrl}` });

  const assetMap = new Map();
  const pageMap = new Map();
  const pageQueue = [{ url: sanitizeUrl(targetUrl), depth: 0 }];
  const visitedPages = new Set();
  const assetQueue = new Set();
  const visitedAssets = new Set();
  const cssFiles = [];

  let pageCount = 0, assetCount = 0, errorCount = 0;

  // ── Phase 1: Crawl pages ──
  updateStats({ phase: 1, phaseLabel: 'Crawling pages' });

  while (pageQueue.length > 0 && pageCount < maxPages && !job.cancelled) {
    const batch = pageQueue.splice(0, 5);
    await Promise.all(batch.map(async ({ url, depth }) => {
      const clean = sanitizeUrl(url);
      if (!clean || visitedPages.has(clean)) return;
      visitedPages.add(clean);

      try {
        await sleep(delay);
        const res = await fetchWithRetry(clean);
        if (!res.ok) { emit('error', { msg: `${res.status} ${clean}` }); errorCount++; return; }
        const ct = res.headers.get('content-type') || '';
        if (!ct.includes('text/html')) return;

        const html = await res.text();
        const finalUrl = sanitizeUrl(res.url);

        let filePath = urlToFilePath(finalUrl, outDir);
        if (!filePath) filePath = path.join(outDir, 'index.html');
        pageMap.set(finalUrl, filePath);
        if (clean !== finalUrl) pageMap.set(clean, filePath);
        pageMap.set('__html__' + finalUrl, html);

        pageCount++;
        updateStats({ pages: pageCount, errors: errorCount });
        emit('page', { msg: clean, file: filePath });

        const $ = cheerio.load(html);
        const attrSels = [['link[href]','href'],['script[src]','src'],['img[src]','src'],
          ['img[data-src]','data-src'],['source[src]','src'],['video[src]','src'],['video[poster]','poster']];
        for (const [sel, attr] of attrSels) {
          $(sel).each((_, el) => {
            const val = $(el).attr(attr);
            if (val) { const r = resolveUrl(finalUrl, val); if (r) assetQueue.add(r); }
          });
        }
        $('[srcset]').each((_, el) => {
          ($(el).attr('srcset') || '').split(',').forEach(p => {
            const u = p.trim().split(/\s+/)[0];
            if (u) { const r = resolveUrl(finalUrl, u); if (r) assetQueue.add(r); }
          });
        });

        if (depth < maxDepth) {
          $('a[href]').each((_, el) => {
            const href = $(el).attr('href');
            if (!href || href.startsWith('#') || href.startsWith('mailto:') || href.startsWith('javascript:')) return;
            const resolved = resolveUrl(finalUrl, href);
            if (!resolved) return;
            const c2 = sanitizeUrl(resolved);
            if (!c2 || !isInternalUrl(c2, targetUrl) || visitedPages.has(c2)) return;
            if (isAssetUrl(c2)) { assetQueue.add(c2); return; }
            pageQueue.push({ url: c2, depth: depth + 1 });
          });
        }
      } catch (e) {
        emit('error', { msg: `${clean}: ${e.message}` });
        errorCount++;
      }
    }));
  }

  emit('info', { msg: `Crawled ${pageCount} pages. Found ${assetQueue.size} assets.` });

  // ── Phase 2: Download assets ──
  updateStats({ phase: 2, phaseLabel: 'Downloading assets' });
  const allAssets = [...assetQueue];
  updateStats({ totalAssets: allAssets.length });

  for (let i = 0; i < allAssets.length && !job.cancelled; i += 5) {
    const batch = allAssets.slice(i, i + 5);
    await Promise.all(batch.map(async (assetUrl) => {
      if (visitedAssets.has(assetUrl)) return;
      visitedAssets.add(assetUrl);
      try {
        const u = new URL(assetUrl);
        let localPath = path.join(outDir, u.pathname.replace(/^\//, ''));
        if (u.search) {
          const ext = path.extname(u.pathname);
          const hash = Buffer.from(u.search).toString('base64').slice(0, 8).replace(/[^a-z0-9]/gi,'');
          localPath = localPath.replace(ext, '') + '_' + hash + ext;
        }
        if (!localPath || localPath === outDir + path.sep) return;

        await sleep(delay);
        const res = await fetchWithRetry(assetUrl);
        if (!res.ok) { errorCount++; return; }

        const dir = path.dirname(localPath);
        if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });
        const buffer = await res.buffer();
        fs.writeFileSync(localPath, buffer);
        assetMap.set(assetUrl, localPath);
        assetCount++;
        updateStats({ assets: assetCount, errors: errorCount });
        emit('asset', { msg: path.basename(localPath) });

        const ext = path.extname(u.pathname).toLowerCase();
        if (ext === '.css') cssFiles.push({ url: assetUrl, file: localPath });
      } catch { errorCount++; }
    }));
  }

  // CSS nested assets
  for (const { url: cssUrl, file: cssFile } of cssFiles) {
    try {
      const cssText = fs.readFileSync(cssFile, 'utf-8');
      for (const nestedUrl of extractUrlsFromCss(cssText, cssUrl)) {
        if (visitedAssets.has(nestedUrl)) continue;
        visitedAssets.add(nestedUrl);
        try {
          const u = new URL(nestedUrl);
          const lp = path.join(outDir, u.pathname.replace(/^\//, ''));
          if (!fs.existsSync(lp)) {
            await sleep(delay);
            const res = await fetchWithRetry(nestedUrl);
            if (!res.ok) continue;
            const dir2 = path.dirname(lp);
            if (!fs.existsSync(dir2)) fs.mkdirSync(dir2, { recursive: true });
            fs.writeFileSync(lp, await res.buffer());
            assetCount++;
            updateStats({ assets: assetCount });
          }
          assetMap.set(nestedUrl, lp);
        } catch {}
      }
    } catch {}
  }

  emit('info', { msg: `Downloaded ${assetCount} assets.` });

  // ── Phase 3: Rewrite HTML ──
  updateStats({ phase: 3, phaseLabel: 'Rewriting links' });
  for (const [key, localPath] of pageMap.entries()) {
    if (key.startsWith('__html__')) continue;
    const rawHtml = pageMap.get('__html__' + key);
    if (!rawHtml) continue;
    try {
      const dir = path.dirname(localPath);
      if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });
      const rewritten = rewriteHtml(rawHtml, key, assetMap, pageMap, outDir);
      fs.writeFileSync(localPath, rewritten, 'utf-8');
    } catch (e) { errorCount++; }
  }

  // Rewrite CSS
  for (const { file: cssFile } of cssFiles) {
    try {
      const cssText = fs.readFileSync(cssFile, 'utf-8');
      fs.writeFileSync(cssFile, rewriteCss(cssText, cssFile, assetMap), 'utf-8');
    } catch {}
  }

  job.status = 'done';
  updateStats({ phase: 4, phaseLabel: 'Complete', pages: pageCount, assets: assetCount, errors: errorCount });
  emit('done', { msg: `Done! ${pageCount} pages, ${assetCount} assets, ${errorCount} errors.`, outDir });
}

// ── API Routes ────────────────────────────────────

app.post('/api/clone', async (req, res) => {
  const { url, maxPages, maxDepth, delay } = req.body;
  if (!url) return res.status(400).json({ error: 'url required' });

  let fullUrl = url.trim();
  if (!fullUrl.startsWith('http://') && !fullUrl.startsWith('https://')) {
    fullUrl = 'https://' + fullUrl;
  }

  const jobId = `job_${Date.now()}`;
  const hostname = new URL(fullUrl).hostname.replace(/[^a-z0-9]/gi, '-');
  const outDir = path.join(__dirname, 'output', hostname + '_' + jobId.slice(-6));

  if (!fs.existsSync(outDir)) fs.mkdirSync(outDir, { recursive: true });

  const job = {
    jobId, url: fullUrl, outDir, status: 'running', cancelled: false,
    logs: [], stats: { phase: 0, pages: 0, assets: 0, errors: 0, totalAssets: 0, phaseLabel: 'Starting' }
  };
  jobs.set(jobId, job);

  res.json({ jobId, outDir });

  // Run async
  runClone(jobId, fullUrl, { maxPages, maxDepth, delay, outDir }).catch(e => {
    const j = jobs.get(jobId);
    if (j) { j.status = 'error'; j.logs.push({ type: 'error', msg: e.message, ts: Date.now() }); }
  });
});

app.post('/api/cancel/:jobId', (req, res) => {
  const job = jobs.get(req.params.jobId);
  if (job) { job.cancelled = true; job.status = 'cancelled'; }
  res.json({ ok: true });
});

app.get('/api/download/:jobId', (req, res) => {
  const job = jobs.get(req.params.jobId);
  if (!job || !fs.existsSync(job.outDir)) return res.status(404).json({ error: 'Not found' });

  const hostname = new URL(job.url).hostname;
  res.setHeader('Content-Disposition', `attachment; filename="${hostname}-clone.zip"`);
  res.setHeader('Content-Type', 'application/zip');

  const archive = archiver('zip', { zlib: { level: 6 } });
  archive.pipe(res);
  archive.directory(job.outDir, hostname + '-clone');
  archive.finalize();
});

app.get('/api/jobs', (req, res) => {
  const list = [...jobs.values()].map(j => ({
    jobId: j.jobId, url: j.url, status: j.status, stats: j.stats
  }));
  res.json(list);
});

const PORT = process.env.PORT || 4000;
server.listen(PORT, () => {
  console.log(`\n✅  SiteMirror running at http://localhost:${PORT}\n`);
});
