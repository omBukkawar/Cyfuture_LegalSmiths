const mongoose = require("mongoose");

// router.param handler: rejects malformed MongoDB ids before they reach a controller
function validateId(req, res, next, id) {
  if (!mongoose.isValidObjectId(id)) {
    return res.status(400).json({ success: false, message: "Invalid ID" });
  }
  next();
}

module.exports = validateId;
