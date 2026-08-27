"use strict";

const { DEFAULT_CATEGORIES, DEFAULT_KEYWORDS, DEFAULT_THRESHOLDS } = require("../config/categories");
const { validateComplaintInput, validateClassificationResult } = require("../schemas/models");

class FallbackClassifier {
  constructor({ categories = DEFAULT_CATEGORIES, keywords = DEFAULT_KEYWORDS, thresholds = DEFAULT_THRESHOLDS } = {}) {
    this.categories = categories;
    this.keywords = keywords;
    this.thresholds = thresholds;
  }

  async classify(input) {
    const complaint = validateComplaintInput(input);
    const text = `${complaint.title} ${complaint.description}`.toLowerCase();
    const scores = this.categories.filter((category) => category !== "other").map((category) => ({
      category,
      score: (this.keywords[category] || []).reduce((total, phrase) => total + (text.includes(phrase) ? (phrase.includes(" ") ? 2 : 1) : 0), 0),
    }));
    const winner = scores.sort((a, b) => b.score - a.score)[0] || { category: "other", score: 0 };
    if (winner.score === 0) return validateClassificationResult({ category: "other", confidence: 0.3, reason: "The complaint does not match a configured category rule.", requires_review: true }, this.categories);
    const confidence = Math.min(0.9, 0.55 + winner.score * 0.12);
    const requires_review = confidence < this.thresholds.minimumClassificationConfidence;
    return validateClassificationResult({ category: winner.category, confidence, reason: `Configured keywords indicate a ${winner.category} issue.`, requires_review }, this.categories);
  }
}

module.exports = { FallbackClassifier };
