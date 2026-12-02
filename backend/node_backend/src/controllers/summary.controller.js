const Summary = require("../models/summary.model.js");
const APIFeatures = require("../utils/apiFeatures.js");
const sendError = require("../utils/sendError.js");

// 1. CREATE: Add a Summary
async function addSummary(req, res) {
  try {
    const { text, title, tags } = req.body;
    if (!text) {
      return res.status(400).json({ success: false, message: "Summary text is required" });
    }

    const userId = req.user.id;

    const summary = new Summary({
      userId: String(userId),
      title: title || "Untitled Summary",
      text,
      tags: tags || [],
    });

    await summary.save();
    return res.status(201).json({ success: true, message: "Summary saved successfully", summary });
  } catch (err) {
    return sendError(res, err, "Error saving summary");
  }
}

// 2. READ ALL: Get Summaries with Filtering, Sorting, Search & Pagination
async function getSummaries(req, res) {
  try {
    // Always scope to the signed-in user; a ?userId= from the client is ignored
    const queryString = { ...req.query, userId: String(req.user.id) };

    const features = new APIFeatures(Summary.find(), queryString)
      .filter()
      .sort()
      .limitFields();

    const total = await Summary.countDocuments(features.filterQuery);

    features.paginate();
    const summaries = await features.query;

    const page = Math.max(1, parseInt(req.query.page, 10) || 1);
    const limit = Math.max(1, Math.min(100, parseInt(req.query.limit, 10) || 10));
    const totalPages = Math.ceil(total / limit) || 1;

    return res.json({
      success: true,
      count: summaries.length,
      pagination: {
        total,
        page,
        limit,
        totalPages,
        hasNextPage: page < totalPages,
        hasPrevPage: page > 1,
      },
      data: summaries,
    });
  } catch (err) {
    return sendError(res, err, "Error fetching summaries");
  }
}

// 3. READ ONE: Get Summary By ID
async function getSummaryById(req, res) {
  try {
    const summary = await Summary.findOne({ _id: req.params.id, userId: String(req.user.id) });
    if (!summary) {
      return res.status(404).json({ success: false, message: "Summary not found" });
    }
    return res.json({ success: true, summary });
  } catch (err) {
    return sendError(res, err, "Error fetching summary");
  }
}

// 4. UPDATE: Update Summary
async function updateSummary(req, res) {
  try {
    const { title, text, tags } = req.body;
    const updates = {};
    if (title !== undefined) updates.title = title;
    if (text !== undefined) updates.text = text;
    if (tags !== undefined) updates.tags = tags;

    const summary = await Summary.findOneAndUpdate({ _id: req.params.id, userId: String(req.user.id) }, updates, {
      new: true,
      runValidators: true,
    });

    if (!summary) {
      return res.status(404).json({ success: false, message: "Summary not found" });
    }

    return res.json({ success: true, message: "Summary updated successfully", summary });
  } catch (err) {
    return sendError(res, err, "Error updating summary");
  }
}

// 5. DELETE: Delete Summary
async function deleteSummary(req, res) {
  try {
    const summary = await Summary.findOneAndDelete({ _id: req.params.id, userId: String(req.user.id) });
    if (!summary) {
      return res.status(404).json({ success: false, message: "Summary not found" });
    }
    return res.json({ success: true, message: "Summary deleted successfully" });
  } catch (err) {
    return sendError(res, err, "Error deleting summary");
  }
}

module.exports = {
  addSummary,
  getSummaries,
  getSummaryById,
  updateSummary,
  deleteSummary,
};
