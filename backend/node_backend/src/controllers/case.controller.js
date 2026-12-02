const Case = require("../models/casePredictor.model.js");
const APIFeatures = require("../utils/apiFeatures.js");
const sendError = require("../utils/sendError.js");

// userId comes only from the verified token (set by verifyToken middleware)
function extractUserId(req) {
  return String(req.user.id);
}

// 1. CREATE: Upload Case Document or Submit Case Facts
async function uploadCase(req, res) {
  try {
    const userId = extractUserId(req);
    const title = req.body?.title || "Legal Case Advisory";
    const caseFacts = req.body?.caseFacts || "";

    const caseData = {
      userId: String(userId),
      title,
      caseFacts,
      status: "pending",
    };

    if (req.file) {
      caseData.originalName = req.file.originalname;
      caseData.mimeType = req.file.mimetype || "application/pdf";
      caseData.fileSize = req.file.size;
      caseData.fileData = req.file.buffer.toString("base64");
    }

    const doc = new Case(caseData);
    await doc.save();

    const responseDoc = doc.toObject();
    delete responseDoc.fileData;

    return res.status(201).json({
      success: true,
      message: "Case created successfully",
      doc: responseDoc,
    });
  } catch (err) {
    return sendError(res, err, "Server error during case upload");
  }
}

// 2. READ ALL: Get Cases with Filtering, Sorting, Field Limiting & Pagination
async function getCases(req, res) {
  try {
    const userId = extractUserId(req);
    // Always scope to the signed-in user; a ?userId= from the client is ignored
    const queryString = { ...req.query, userId };
    if (!queryString.sort) {
      queryString.sort = "-createdAt";
    }

    const features = new APIFeatures(Case.find(), queryString)
      .filter()
      .sort()
      .limitFields();

    const total = await Case.countDocuments(features.filterQuery);

    features.paginate();
    const docs = await features.query;

    const page = Math.max(1, parseInt(req.query.page, 10) || 1);
    const limit = Math.max(1, Math.min(100, parseInt(req.query.limit, 10) || 10));
    const totalPages = Math.ceil(total / limit) || 1;

    return res.json({
      success: true,
      count: docs.length,
      pagination: {
        total,
        page,
        limit,
        totalPages,
        hasNextPage: page < totalPages,
        hasPrevPage: page > 1,
      },
      data: docs,
    });
  } catch (err) {
    return sendError(res, err, "Error fetching cases");
  }
}

// 3. READ ONE: Get Case By ID
async function getCaseById(req, res) {
  try {
    const doc = await Case.findOne({ _id: req.params.id, userId: String(req.user.id) });
    if (!doc) {
      return res.status(404).json({ success: false, message: "Case not found" });
    }
    return res.json({ success: true, doc });
  } catch (err) {
    return sendError(res, err, "Error fetching case details");
  }
}

// 4. UPDATE: Update Case Metadata (title, caseFacts, status)
async function updateCase(req, res) {
  try {
    const allowedUpdates = ["title", "caseFacts", "status", "prediction"];
    const updates = {};
    for (const key of Object.keys(req.body)) {
      if (allowedUpdates.includes(key)) {
        updates[key] = req.body[key];
      }
    }

    const doc = await Case.findOneAndUpdate({ _id: req.params.id, userId: String(req.user.id) }, updates, {
      new: true,
      runValidators: true,
    });

    if (!doc) {
      return res.status(404).json({ success: false, message: "Case not found" });
    }

    return res.json({ success: true, message: "Case updated successfully", doc });
  } catch (err) {
    return sendError(res, err, "Error updating case");
  }
}

// 5. UPDATE: Save Case Prediction Results (supports both existing ID or creating new from body)
async function saveCasePrediction(req, res) {
  try {
    const userId = extractUserId(req);
    const { prediction, caseFacts, title, caseType, jurisdiction, incidentDate } = req.body;
    if (!prediction) {
      return res.status(400).json({ success: false, message: "Prediction data required" });
    }

    let doc;
    if (req.params.id) {
      doc = await Case.findOneAndUpdate({ _id: req.params.id, userId: String(req.user.id) },
        {
          prediction,
          status: "completed",
          ...(caseFacts ? { caseFacts } : {}),
          ...(title ? { title } : {}),
        },
        { new: true, runValidators: true }
      );
    }

    if (!doc && req.params.id) {
      return res.status(404).json({ success: false, message: "Case not found" });
    }

    if (!doc) {
      const caseTitle = title || prediction.title || (caseFacts ? caseFacts.slice(0, 50) + "..." : "Legal Case Outcome Assessment");
      doc = new Case({
        userId: String(userId),
        title: caseTitle,
        caseFacts: caseFacts || "",
        caseType,
        jurisdiction,
        incidentDate,
        status: "completed",
        prediction,
      });
      await doc.save();
    }

    return res.json({ success: true, message: "Case prediction saved", doc });
  } catch (err) {
    return sendError(res, err, "Error saving case prediction");
  }
}

// 6. DELETE: Delete a Case
async function deleteCase(req, res) {
  try {
    const doc = await Case.findOneAndDelete({ _id: req.params.id, userId: String(req.user.id) });
    if (!doc) {
      return res.status(404).json({ success: false, message: "Case not found" });
    }
    return res.json({ success: true, message: "Case deleted successfully" });
  } catch (err) {
    return sendError(res, err, "Error deleting case");
  }
}

// 7. DOWNLOAD / STREAM Case File
async function downloadCase(req, res) {
  try {
    const doc = await Case.findOne({ _id: req.params.id, userId: String(req.user.id) }).select("+fileData");
    if (!doc || !doc.fileData) {
      return res.status(404).json({ success: false, message: "File content not found" });
    }

    const fileBuffer = Buffer.from(doc.fileData, "base64");
    res.attachment(doc.originalName);
    res.setHeader("Content-Type", doc.mimeType || "application/pdf");
    res.setHeader("Content-Length", fileBuffer.length);

    return res.send(fileBuffer);
  } catch (err) {
    return sendError(res, err, "Error downloading case file");
  }
}

module.exports = {
  uploadCase,
  getCases,
  getCaseById,
  updateCase,
  saveCasePrediction,
  deleteCase,
  downloadCase,
};
