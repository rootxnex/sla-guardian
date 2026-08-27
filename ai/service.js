"use strict";

const { FallbackClassifier } = require("./classifier/fallback-classifier");
const { ClassificationService } = require("./classifier/service");
const { recommendDepartment } = require("./department-recommender");
const { LocalEmbeddingService } = require("./embeddings/local-embedding-service");
const { DuplicateDetector } = require("./duplicates/detector");
const { PossibleIncidentClusterer } = require("./incidents/cluster");

function createAIService(options = {}) {
  const fallbackClassifier = options.fallbackClassifier || new FallbackClassifier(options);
  const classifier = new ClassificationService({ providerClassifier: options.providerClassifier, fallbackClassifier });
  const embeddings = options.embeddingService || new LocalEmbeddingService();
  const duplicates = new DuplicateDetector({ embeddingService: embeddings, threshold: options.thresholds?.duplicateSimilarity });
  const incidents = new PossibleIncidentClusterer({ embeddingService: embeddings, threshold: options.thresholds?.incidentSimilarity, minimumComplaints: options.thresholds?.minimumIncidentComplaints });
  return {
    async analyzeComplaint(complaint, existingComplaints = []) {
      const classification = await classifier.classify(complaint);
      return { classification, department_recommendation: recommendDepartment(classification, options.departments), ...(await duplicates.findCandidates(complaint, existingComplaints)), possible_incident: null };
    },
    findPossibleIncidents: (complaints, classifications) => incidents.findPossibleIncidents(complaints, classifications),
  };
}

module.exports = { createAIService };
