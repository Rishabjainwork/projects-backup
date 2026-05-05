// ============================================================
//  IRCTC Auto Booker — Express + WebSocket Server
//  server.js  (fixed)
// ============================================================

const express    = require("express");
const http       = require("http");
const WebSocket  = require("ws");
const path       = require("path");
const { exec }   = require("child_process");
const { STATIONS }  = require("./stations");
const { runBooking } = require("./booker");

const app    = express();
const server = http.createServer(app);

app.use(express.json());
app.use(express.static(path.join(__dirname, "public")));

// ── API: Station search ──────────────────────────────────────────────────────
app.get("/api/stations", (req, res) => {
  const q = (req.query.q || "").toLowerCase().trim();
  if (!q) return res.json([]);
  const results = STATIONS.filter(
    s =>
      s.name.toLowerCase().includes(q) ||
      s.code.toLowerCase().includes(q) ||
      s.state.toLowerCase().includes(q)
  ).slice(0, 10);
  res.json(results);
});

// ── API: All stations ────────────────────────────────────────────────────────
app.get("/api/stations/all", (_req, res) => res.json(STATIONS));

// ── Health check ─────────────────────────────────────────────────────────────
app.get("/ping", (_req, res) => res.send("pong"));

// ── WebSocket ────────────────────────────────────────────────────────────────
const wss = new WebSocket.Server({ server });

wss.on("connection", (ws, req) => {
  console.log(`[WS] Client connected`);
  ws.send(JSON.stringify({ type: "success", msg: "✅ Connected to server!" }));

  ws.on("message", async raw => {
    let data;
    try { data = JSON.parse(raw); } catch { return; }

    if (data.action === "start_booking") {
      console.log("[SERVER] Booking:", data.details.fromStation, "->", data.details.toStation);
      ws.send(JSON.stringify({ type: "info", msg: "🎬 Booking process initiated..." }));
      runBooking(data.details, ws).catch(err => {
        ws.send(JSON.stringify({ type: "error", msg: "Fatal: " + err.message }));
      });
    }
  });

  ws.on("error", err => console.error("[WS] Error:", err.message));
  ws.on("close", () => console.log("[WS] Client disconnected"));
});

// ── Open browser helper ───────────────────────────────────────────────────────
function openBrowser(url) {
  const cmds = { darwin: "open", win32: "start", linux: "xdg-open" };
  const cmd  = cmds[process.platform] || "xdg-open";
  exec(cmd + ' "' + url + '"', () => {});
}

// ── Try ports until one is free ───────────────────────────────────────────────
function startOnPort(port) {
  server.listen(port, "0.0.0.0", () => {
    const url = "http://localhost:" + port;
    console.log("");
    console.log("╔══════════════════════════════════════════╗");
    console.log("║  🚆  IRCTC Auto Booker is running!        ║");
    console.log("║                                          ║");
    console.log("║  👉  " + url.padEnd(36) + "║");
    console.log("║                                          ║");
    console.log("║  Press Ctrl+C to stop                    ║");
    console.log("╚══════════════════════════════════════════╝");
    console.log("");
    openBrowser(url);
  });

  server.on("error", err => {
    if (err.code === "EADDRINUSE") {
      console.warn("[SERVER] Port " + port + " is busy, trying " + (port + 1) + "...");
      server.removeAllListeners("error");
      startOnPort(port + 1);
    } else {
      console.error("[SERVER] Fatal error:", err.message);
      process.exit(1);
    }
  });
}

startOnPort(parseInt(process.env.PORT || "3000"));