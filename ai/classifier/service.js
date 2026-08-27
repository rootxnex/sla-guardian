"use strict";

class ClassificationService {
  constructor({ providerClassifier = null, fallbackClassifier }) { this.providerClassifier = providerClassifier; this.fallbackClassifier = fallbackClassifier; }
  async classify(complaint) {
    if (this.providerClassifier) {
      try { return await this.providerClassifier.classify(complaint); } catch (_) { /* Invalid/provider output never becomes application state. */ }
    }
    return this.fallbackClassifier.classify(complaint);
  }
}

module.exports = { ClassificationService };
