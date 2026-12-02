const express = require("express");
const router = express.Router();
const { verifyToken } = require("../middlewares/auth.middleware.js");
const validateId = require("../middlewares/validateId.middleware.js");
const { saveLimiter } = require("../middlewares/rateLimit.middleware.js");
const overrideQuery = require("../utils/overrideQuery.js");

router.param("id", validateId);

const {
  uploadCase,
  getCases,
  getCaseById,
  updateCase,
  saveCasePrediction,
  deleteCase,
  downloadCase,
} = require("../controllers/case.controller.js");
const upload = require("../middlewares/upload.middleware.js");

const aliasRecentCases = overrideQuery({ sort: "-createdAt", limit: "5" });
const aliasCompletedCases = overrideQuery({ status: "completed", sort: "-createdAt" });

// Aliased Routes
router.get("/cases/recent", verifyToken, aliasRecentCases, getCases);
router.get("/cases/completed", verifyToken, aliasCompletedCases, getCases);

// Create
router.post("/upload-case", verifyToken, saveLimiter, upload.single("file"), uploadCase);
router.post("/cases", verifyToken, saveLimiter, upload.single("file"), uploadCase);

// Read All (with filtering, sorting, field limiting, search & pagination)
router.get("/cases", verifyToken, getCases);

// Read One
router.get("/cases/:id", verifyToken, getCaseById);

// Update
router.patch("/cases/:id", verifyToken, updateCase);
router.patch("/cases/:id/prediction", verifyToken, saveCasePrediction);
router.post("/cases/save-prediction", verifyToken, saveLimiter, saveCasePrediction);

// Delete
router.delete("/cases/:id", verifyToken, deleteCase);

// Download
router.get("/cases/:id/download", verifyToken, downloadCase);

module.exports = router;
