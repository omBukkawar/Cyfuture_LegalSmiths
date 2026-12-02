const express = require("express");
const cors = require("cors");
const cookieParser = require("cookie-parser");
const mongoose = require("mongoose");

const authRoutes = require("./routes/auth.routes.js");
const contractRoutes = require("./routes/contract.routes.js");
const caseRoutes = require("./routes/case.routes.js");
const summaryRoutes = require("./routes/summary.routes.js");
const chatRoutes = require("./routes/chat.routes.js");
const contactRoutes = require("./routes/contact.routes.js");
const { generalLimiter } = require("./middlewares/rateLimit.middleware.js");

const app = express();

// Behind a reverse proxy (Render), the client IP is in X-Forwarded-For.
// Set TRUST_PROXY_HOPS to the number of proxies in front of this service.
const trustProxyHops = Number(process.env.TRUST_PROXY_HOPS ?? (process.env.NODE_ENV === "production" ? 1 : 0));
if (trustProxyHops > 0) app.set("trust proxy", trustProxyHops);

// ── Global Middleware ────────────────────────────────────────
// Exact-match CORS allowlist: localhost (dev), our Render services, and ALLOWED_ORIGINS.
// Never allow all of *.onrender.com: anyone can host a site there.
const defaultAllowedOrigins = [
  "http://localhost:5173",
  "http://localhost:3000",
  "https://legalsmiths.onrender.com",
  "https://legalsmiths-ai.onrender.com",
  "https://legalsmiths-node.onrender.com",
];

const configuredOrigins = process.env.ALLOWED_ORIGINS
  ? process.env.ALLOWED_ORIGINS.split(",").map((o) => o.trim()).filter(Boolean)
  : [];

const allowedOriginsSet = new Set([...defaultAllowedOrigins, ...configuredOrigins]);

app.use(
  cors({
    origin: function (origin, callback) {
      if (!origin) return callback(null, true);
      if (allowedOriginsSet.has(origin)) {
        return callback(null, true);
      }
      const err = new Error("Origin not allowed by CORS policy");
      err.status = 403;
      return callback(err);
    },
    credentials: true,
    methods: ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allowedHeaders: ["Content-Type", "Authorization", "X-Requested-With", "x-user-id", "Accept", "Origin"],
  })
);

app.use(express.json({ limit: "2mb" }));
app.use(cookieParser());
app.use((req, res, next) => {
  req.body ??= {}; // Express 5 leaves body undefined when nothing was sent
  next();
});

// ── Health check (tests DB connectivity) ────────────────────
app.get("/health", async (req, res) => {
  const mongoState = mongoose.connection.readyState;
  // 0=disconnected 1=connected 2=connecting 3=disconnecting
  const mongoStatus = ["disconnected", "connected", "connecting", "disconnecting"][mongoState] || "unknown";
  const healthy = mongoState === 1;
  res.status(healthy ? 200 : 503).json({
    status: healthy ? "healthy" : "degraded",
    mongodb: mongoStatus,
    timestamp: new Date().toISOString(),
  });
});

app.use(generalLimiter);

// ── Routes ───────────────────────────────────────────────────
// 1. Root Routes (ensures 100% backward compatibility with legacy frontend callers: /login, /register, /sessions, etc.)
app.use("/", authRoutes);
app.use("/", contractRoutes);
app.use("/", caseRoutes);
app.use("/", summaryRoutes);
app.use("/", chatRoutes);
app.use("/", contactRoutes);

// 2. Namespaced API Routes (modern REST architecture: /api/auth, /api/contracts, etc.)
app.use("/api/auth", authRoutes);
app.use("/api/contracts", contractRoutes);
app.use("/api/cases", caseRoutes);
app.use("/api/summaries", summaryRoutes);
app.use("/api/chats", chatRoutes);

// ── 404 ──────────────────────────────────────────────────────
app.use((req, res) => {
  res.status(404).json({ success: false, message: "Route not found" });
});

// ── Global Error Handler ─────────────────────────────────────
app.use((err, req, res, next) => {
  const status = err.code === "LIMIT_FILE_SIZE" ? 413 : err.name === "MulterError" ? 400 : err.status || 500;
  if (status >= 500) console.error("Server Error:", err);
  res.status(status).json({
    success: false,
    message: status >= 500 ? "Internal Server Error" : err.message,
  });
});

module.exports = app;
