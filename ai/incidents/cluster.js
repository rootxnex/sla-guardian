"use strict";

const { DEFAULT_THRESHOLDS } = require("../config/categories");
const { validateComplaintInput } = require("../schemas/models");
const { cosineSimilarity } = require("../embeddings/local-embedding-service");
const { complaintText } = require("../duplicates/detector");

class PossibleIncidentClusterer {
  constructor({ embeddingService, threshold = DEFAULT_THRESHOLDS.incidentSimilarity, minimumComplaints = DEFAULT_THRESHOLDS.minimumIncidentComplaints } = {}) { this.embeddingService = embeddingService; this.threshold = threshold; this.minimumComplaints = minimumComplaints; }
  async findPossibleIncidents(complaints, classifications = {}) {
    const prepared = await Promise.all((complaints || []).map(async (raw) => { const complaint = validateComplaintInput(raw); return { complaint, vector: await this.embeddingService.embed(complaintText(complaint)) }; }));
    const groups = [];
    for (const item of prepared) {
      const group = groups.find((candidate) => cosineSimilarity(item.vector, candidate[0].vector) >= this.threshold);
      (group || groups[groups.push([]) - 1]).push(item);
    }
    return groups.filter((group) => group.length >= this.minimumComplaints).map((group, index) => {
      const counts = group.reduce((all, item) => { const category = classifications[item.complaint.complaint_id]?.category || item.complaint.category || "other"; all[category] = (all[category] || 0) + 1; return all; }, {});
      const category = Object.entries(counts).sort((a, b) => b[1] - a[1])[0][0];
      const pairs = group.flatMap((item, left) => group.slice(left + 1).map((other) => cosineSimilarity(item.vector, other.vector)));
      const confidence = pairs.length ? Number((pairs.reduce((sum, value) => sum + value, 0) / pairs.length).toFixed(3)) : 1;
      return { incident_cluster_id: `POSSIBLE-INC-${String(index + 1).padStart(3, "0")}`, category, complaint_count: group.length, complaint_ids: group.map((item) => item.complaint.complaint_id), confidence, reason: `Multiple semantically similar ${category} complaints indicate a possible emerging issue.` };
    });
  }
}

module.exports = { PossibleIncidentClusterer };
