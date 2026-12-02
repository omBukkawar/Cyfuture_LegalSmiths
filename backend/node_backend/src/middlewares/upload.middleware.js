const multer = require("multer");

// Multer memory storage with 10MB limit
const storage = multer.memoryStorage();

const upload = multer({
  storage,
  defParamCharset: "utf8", // Keep non-English file names readable
  limits: { fileSize: 10 * 1024 * 1024 }, // 10 MB limit
});

module.exports = upload;

