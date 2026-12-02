const jwt = require("jsonwebtoken");
const { rateLimit, ipKeyGenerator } = require("express-rate-limit");

const WINDOW_MS = 15 * 60 * 1000;

// Signed-in users get their own quota; everyone else is counted by IP.
// The token signature is verified so a forged token cannot mint fresh quotas.
function userOrIpKey(req) {
  const header = req.headers.authorization;
  const token = header?.startsWith("Bearer ") ? header.slice(7) : req.cookies?.accessToken;
  if (token) {
    try {
      return `user:${jwt.verify(token, process.env.ACCESS_TOKEN_SECRET).id}`;
    } catch {
      // Fall through to IP
    }
  }
  return ipKeyGenerator(req.ip);
}

function createLimiter(options) {
  const { message, ...rest } = options;
  return rateLimit({
    windowMs: WINDOW_MS,
    standardHeaders: true,
    legacyHeaders: false,
    message: { success: false, message },
    ...rest,
  });
}

// Every request: 300 per 15 min
const generalLimiter = createLimiter({
  limit: 300,
  keyGenerator: userOrIpKey,
  message: "Too many requests. Please slow down.",
});

// Failed logins only: 20 per 15 min per IP (brute-force protection)
const loginLimiter = createLimiter({
  limit: 20,
  skipSuccessfulRequests: true,
  message: "Too many failed login attempts. Please try again in 15 minutes.",
});

// New accounts: 20 per 15 min per IP
const registerLimiter = createLimiter({
  limit: 20,
  message: "Too many registrations from this network. Please try again in 15 minutes.",
});

// Saving documents and AI results: 60 per 15 min per user
const saveLimiter = createLimiter({
  limit: 60,
  keyGenerator: userOrIpKey,
  message: "Save limit reached. Please wait 15 minutes before trying again.",
});

// Public contact form: 5 per 15 min per IP
const contactLimiter = createLimiter({
  limit: 5,
  message: "Too many inquiries. Please try again in 15 minutes.",
});

module.exports = { generalLimiter, loginLimiter, registerLimiter, saveLimiter, contactLimiter };
