const mongoose = require("mongoose");

// Validation problems are the caller's fault (400); everything else is logged as a 500.
function sendError(res, err, context) {
  if (err instanceof mongoose.Error.ValidationError) {
    const message = Object.values(err.errors).map((e) => e.message).join("; ");
    return res.status(400).json({ success: false, message });
  }
  if (err instanceof mongoose.Error.CastError) {
    return res.status(400).json({ success: false, message: `Invalid value for ${err.path}` });
  }
  console.error(`${context}:`, err);
  return res.status(500).json({ success: false, message: context });
}

module.exports = sendError;
