"use strict";

const { DEFAULT_THRESHOLDS } = require("../config/categories");
const { validateComplaintInput, validateDuplicateCandidate } = require("../schemas/models");
const { cosineSimilarity } = require("../embeddings/local-embedding-service");

function complaintText(complaint) { return `${complaint.title} ${complaint.description}`; }

class DuplicateDetector {
  constructor({ embeddingService, threshold = DEFAULT_THRESHOLDS.duplicateSimilarity } = {}) { this.embeddingService = embeddingService; this.threshold = threshold; }
  async findCandidates(newComplaint, existingComplaints) {
    const source = validateComplaintInput(newComplaint);
    const sourceVector = await this.embeddingService.embed(complaintText(source));
    const candidates = [];
    for (const raw of existingComplaints || []) {
      const complaint = validateComplaintInput(raw);
      if (complaint.complaint_id === source.complaint_id) continue;
      const similarity = cosineSimilarity(sourceVector, await this.embeddingService.embed(complaintText(complaint)));
      if (similarity >= this.threshold) candidates.push(validateDuplicateCandidate({ complaint_id: complaint.complaint_id, similarity: Number(similarity.toFixed(3)), reason: "Both complaints describe closely related support issue concepts." }));
    }
    return { duplicate_candidates: candidates.sort((a, b) => b.similarity - a.similarity) };
  }
}

module.exports = { DuplicateDetector, complaintText };
