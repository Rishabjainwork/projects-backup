// ============================================================
//  IRCTC Auto Booker — Playwright Stealth Engine
//  booker.js
// ============================================================

const { chromium } = require("playwright");

// ── Stealth patch (applied directly without playwright-extra) ──────────────
async function applyStealthPatches(page) {
  await page.addInitScript(() => {
    // 1. Hide webdriver flag
    Object.defineProperty(navigator, "webdriver", { get: () => undefined });

    // 2. Mock languages
    Object.defineProperty(navigator, "languages", { get: () => ["en-IN", "en", "hi"] });

    // 3. Mock plugins (empty in headless)
    Object.defineProperty(navigator, "plugins", {
      get: () => [1, 2, 3, 4, 5],
    });

    // 4. Chrome runtime object
    window.chrome = {
      runtime: {
        connect: () => {},
        sendMessage: () => {},
      },
    };

    // 5. Permissions API – make it look real
    const originalQuery = window.navigator.permissions?.query;
    if (originalQuery) {
      window.navigator.permissions.query = (parameters) =>
        parameters.name === "notifications"
          ? Promise.resolve({ state: Notification.permission })
          : originalQuery(parameters);
    }

    // 6. Hide automation-related console props
    const originalConsole = window.console;
    window.__defineGetter__("console", () => originalConsole);
  });
}

// ── Human-like typing helper ───────────────────────────────────────────────
async function humanType(page, selector, text, opts = {}) {
  await page.click(selector);
  await page.waitForTimeout(120 + Math.random() * 200);
  for (const char of text) {
    await page.keyboard.type(char, { delay: 60 + Math.random() * 120 });
  }
}

// ── Random mouse jitter helper ─────────────────────────────────────────────
async function jitterMouse(page) {
  const x = 200 + Math.floor(Math.random() * 600);
  const y = 150 + Math.floor(Math.random() * 300);
  await page.mouse.move(x, y, { steps: 10 });
  await page.waitForTimeout(100 + Math.random() * 200);
}

// ── Reliable element waiter ────────────────────────────────────────────────
async function waitAndClick(page, selector, timeout = 30000) {
  await page.waitForSelector(selector, { state: "visible", timeout });
  await page.waitForTimeout(200 + Math.random() * 300);
  await page.click(selector);
}

// ══════════════════════════════════════════════════════════════════════════════
//  MAIN BOOKING FUNCTION
//  Called from server.js with booking details + a ws (WebSocket) for logging
// ══════════════════════════════════════════════════════════════════════════════
async function runBooking(details, ws) {
  const log = (msg, type = "info") => {
    console.log(`[BOOKER] ${msg}`);
    if (ws && ws.readyState === 1) {
      ws.send(JSON.stringify({ type, msg }));
    }
  };

  const {
    username,
    password,
    fromStation,   // station code e.g. "INDB"
    toStation,     // station code e.g. "NDLS"
    journeyDate,   // "DD/MM/YYYY"
    trainNo,       // e.g. "12919"  (empty = pick first available)
    classType,     // "SL" | "3A" | "2A" | "1A" | "CC" | "2S"
    quota,         // "GENERAL" | "TATKAL" | "PREMIUM TATKAL"
    passengers,    // [{ name, age, gender, berth }]
  } = details;

  let browser;
  try {
    // ── Launch browser ───────────────────────────────────────────────────────
    log("🚀 Launching stealth browser...");
    browser = await chromium.launch({
      headless: false,          // Keep visible so user can complete OTP/CAPTCHA
      slowMo: 50,
      args: [
        "--disable-blink-features=AutomationControlled",
        "--disable-infobars",
        "--no-sandbox",
        "--disable-setuid-sandbox",
        "--disable-dev-shm-usage",
        "--window-size=1280,800",
        "--lang=en-IN",
      ],
      ignoreDefaultArgs: ["--enable-automation"],
    });

    const context = await browser.newContext({
      userAgent:
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
      viewport: { width: 1280, height: 800 },
      locale: "en-IN",
      timezoneId: "Asia/Kolkata",
      geolocation: { latitude: 22.7196, longitude: 75.8577 }, // Indore
      permissions: ["geolocation"],
      extraHTTPHeaders: {
        "Accept-Language": "en-IN,en;q=0.9,hi;q=0.8",
      },
    });

    const page = await context.newPage();
    await applyStealthPatches(page);

    // Intercept common analytics/bot-detection endpoints
    await page.route("**/*clarity*", route => route.abort());
    await page.route("**/*fingerprint*", route => route.abort());

    // ── Step 1: Navigate to IRCTC ────────────────────────────────────────────
    log("🌐 Opening IRCTC website...");
    await page.goto("https://www.irctc.co.in/nget/train-search", {
      waitUntil: "domcontentloaded",
      timeout: 60000,
    });
    await page.waitForTimeout(2000 + Math.random() * 1000);
    await jitterMouse(page);

    // ── Step 2: Login ────────────────────────────────────────────────────────
    log("🔐 Starting login process...");
    // Click the LOGIN button in the nav
    await waitAndClick(page, "a.search_btn_style[aria-label='LOGIN']", 20000);
    await page.waitForTimeout(1000);

    // Username
    log("✏️  Entering username...");
    await humanType(page, "input#userId", username);
    await page.waitForTimeout(400);

    // Password
    log("✏️  Entering password...");
    await humanType(page, "input#pwd", password);
    await page.waitForTimeout(400);

    // ── CAPTCHA PAUSE ──────────────────────────────────────────────────────
    log("⏸️  CAPTCHA detected — waiting for manual completion...", "captcha");
    log("👉 Please solve the CAPTCHA in the browser window and click LOGIN.", "captcha");

    // Wait for successful login: look for username display or dashboard element
    await page.waitForSelector("div.username", { timeout: 120000 });
    log("✅ Login successful!", "success");
    await page.waitForTimeout(1500);

    // ── Step 3: Fill journey details ─────────────────────────────────────────
    log("🚉 Filling source station...");
    await page.waitForSelector("input#origin", { state: "visible" });
    await page.triple_click?.("input#origin") || await page.click("input#origin", { clickCount: 3 });
    await page.keyboard.type(fromStation, { delay: 80 });
    await page.waitForTimeout(1200);
    // Pick first suggestion
    await page.waitForSelector("li.ac_item", { timeout: 10000 });
    await page.click("li.ac_item:first-child");
    await page.waitForTimeout(500);

    log("🚉 Filling destination station...");
    await page.click("input#destination", { clickCount: 3 });
    await page.keyboard.type(toStation, { delay: 80 });
    await page.waitForTimeout(1200);
    await page.waitForSelector("li.ac_item", { timeout: 10000 });
    await page.click("li.ac_item:first-child");
    await page.waitForTimeout(500);

    // ── Journey Date ──────────────────────────────────────────────────────────
    log("📅 Setting journey date...");
    await page.click("input#jorneyDate", { clickCount: 3 });
    await page.keyboard.type(journeyDate);
    await page.waitForTimeout(500);
    // Close datepicker if opened
    try { await page.keyboard.press("Escape"); } catch (_) {}
    await page.waitForTimeout(300);

    // ── Quota ─────────────────────────────────────────────────────────────────
    if (quota && quota !== "GENERAL") {
      log(`🎫 Setting quota: ${quota}...`);
      await page.selectOption("select#journeyQuota", { label: quota });
      await page.waitForTimeout(300);
    }

    // ── Search Trains ─────────────────────────────────────────────────────────
    log("🔍 Searching for trains...");
    await waitAndClick(page, "button#search_btn");
    await page.waitForTimeout(3000);

    // ── Step 4: Select Train ──────────────────────────────────────────────────
    log("🚆 Selecting train...");
    if (trainNo) {
      // Find the specific train row
      const trainSelector = `div.train-heading b:text("${trainNo}")`;
      await page.waitForSelector(trainSelector, { timeout: 15000 });
      log(`✅ Found train ${trainNo}`);
      await page.click(trainSelector);
    } else {
      // Click first available train
      await page.waitForSelector("div.train-heading b", { timeout: 15000 });
      await page.click("div.train-heading b");
      log("✅ Selected first available train");
    }
    await page.waitForTimeout(1500);

    // ── Step 5: Select Class ──────────────────────────────────────────────────
    log(`💺 Selecting class: ${classType}...`);
    const classSelector = `li:has(div[title="${classType}"])`;
    try {
      await page.waitForSelector(classSelector, { timeout: 10000 });
      await page.click(classSelector);
    } catch {
      // Fallback: find availability cell that matches class
      await page.click(`div.pre-avl:has-text("${classType}")`);
    }
    await page.waitForTimeout(1000);

    // Book now button
    await waitAndClick(page, "button:text('Book Now')", 15000);
    await page.waitForTimeout(2000);

    // ── Step 6: Fill Passengers ───────────────────────────────────────────────
    log("👤 Filling passenger details...");
    for (let i = 0; i < passengers.length; i++) {
      const p = passengers[i];
      log(`  → Passenger ${i + 1}: ${p.name}`);
      // Name
      await page.fill(`input[placeholder="Passenger Name"][data-index="${i}"], input.psgr_nm:nth-of-type(${i + 1})`, p.name);
      await page.waitForTimeout(200);
      // Age
      await page.fill(`input[placeholder="Age"][data-index="${i}"], input.psgr_age:nth-of-type(${i + 1})`, String(p.age));
      await page.waitForTimeout(200);
      // Gender
      await page.selectOption(`select.psgr_gndr:nth-of-type(${i + 1}), select[data-field="gender"][data-index="${i}"]`, p.gender);
      await page.waitForTimeout(200);
      // Berth preference
      if (p.berth) {
        await page.selectOption(`select.psgr_brth:nth-of-type(${i + 1}), select[data-field="berth"][data-index="${i}"]`, p.berth);
      }
    }

    // ── Step 7: Continue to payment ───────────────────────────────────────────
    log("💳 Proceeding to payment...");
    await waitAndClick(page, "button:text('Continue')", 15000);
    await page.waitForTimeout(2000);

    // ── OTP PAUSE ─────────────────────────────────────────────────────────────
    log("⏸️  OTP verification required — please complete on your phone.", "otp");
    log("👉 Enter the OTP sent to your registered mobile number.", "otp");

    // Wait for payment page
    await page.waitForURL(/payment|irctcpay/i, { timeout: 120000 });
    log("💳 Payment page reached — please complete payment.", "payment");

    // Keep browser open until user closes it
    log("✅ Booking flow complete! Complete payment in the browser.", "success");

    // Listen for the page to close
    await page.waitForEvent("close", { timeout: 600000 }).catch(() => {});
    log("🔒 Browser closed by user.", "info");

  } catch (err) {
    log(`❌ Error: ${err.message}`, "error");
    console.error(err);
  } finally {
    if (browser) {
      // Small delay before closing so user sees final state
      await new Promise(r => setTimeout(r, 3000));
      await browser.close().catch(() => {});
    }
  }
}

module.exports = { runBooking };
