const mongoose = require("mongoose");

const ContactMessageSchema = new mongoose.Schema(
  {
    name: { type: String, required: [true, "Name is required"], trim: true, maxlength: [200, "Name too long"] },
    email: {
      type: String,
      required: [true, "Email is required"],
      trim: true,
      maxlength: [320, "Email too long"],
      match: [/^[^\s@]+@[^\s@]+\.[^\s@]+$/, "Invalid email address"],
    },
    question: {
      type: String,
      required: [true, "Question is required"],
      trim: true,
      maxlength: [5000, "Question cannot exceed 5,000 characters"],
    },
  },
  { timestamps: true }
);

module.exports = mongoose.model("ContactMessage", ContactMessageSchema, "contact_messages");
