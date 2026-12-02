const express = require("express");
const router = express.Router();
const { verifyToken } = require("../middlewares/auth.middleware.js");
const validateId = require("../middlewares/validateId.middleware.js");
const { saveLimiter } = require("../middlewares/rateLimit.middleware.js");
const overrideQuery = require("../utils/overrideQuery.js");

router.param("id", validateId);

const {
  uploadContract,
  getContracts,
  getContractById,
  updateContract,
  saveContractAnalysis,
  saveCompleteAudit,
  deleteContract,
  downloadContract,
} = require("../controllers/contract.controller.js");
const upload = require("../middlewares/upload.middleware.js");

const aliasHighRiskContracts = overrideQuery({
  "analysis.risk_assessment.overall_level": "High",
  sort: "-createdAt",
  limit: "5",
});
const aliasRecentContracts = overrideQuery({ sort: "-createdAt", limit: "5" });

// Aliased Routes
router.get("/contracts/high-risk", verifyToken, aliasHighRiskContracts, getContracts);
router.get("/contracts/recent", verifyToken, aliasRecentContracts, getContracts);

// Create (File Upload or Text)
router.post("/upload-contract", verifyToken, saveLimiter, upload.single("file"), uploadContract);
router.post("/contracts", verifyToken, saveLimiter, upload.single("file"), uploadContract);

// Save complete audit report (analysis + contract text)
router.post("/contracts/save-audit", verifyToken, saveLimiter, saveCompleteAudit);

// Read All (with filtering, sorting, field limiting, search & pagination)
router.get("/contracts", verifyToken, getContracts);

// Read One
router.get("/contracts/:id", verifyToken, getContractById);

// Update
router.patch("/contracts/:id", verifyToken, updateContract);
router.patch("/contracts/:id/analysis", verifyToken, saveContractAnalysis);

// Delete
router.delete("/contracts/:id", verifyToken, deleteContract);

// Download / Stream File
router.get("/contracts/:id/download", verifyToken, downloadContract);

module.exports = router;
