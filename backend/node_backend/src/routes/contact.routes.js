const express = require("express");
const router = express.Router();
const ContactMessage = require("../models/contactMessage.model.js");
const sendError = require("../utils/sendError.js");
const { contactLimiter } = require("../middlewares/rateLimit.middleware.js");

router.post("/contact", contactLimiter, async (req, res) => {
  try {
    const { name, email, question } = req.body;
    await ContactMessage.create({ name, email, question });
    return res.status(201).json({ success: true, message: "Inquiry received" });
  } catch (err) {
    return sendError(res, err, "Error saving inquiry");
  }
});

module.exports = router;
