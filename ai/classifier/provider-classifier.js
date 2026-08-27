"use strict";

const { validateClassificationResult } = require("../schemas/models");
const { DEFAULT_CATEGORIES } = require("../config/categories");

class ProviderClassifier {
  // provider is injected by the host application and must return an object or JSON object string.
  constructor(provider, { categories = DEFAULT_CATEGORIES, timeoutMs = 3000 } = {}) { this.provider = provider; this.categories = categories; this.timeoutMs = timeoutMs; }
  async classify(complaint) {
    if (!this.provider || typeof this.provider.classify !== "function") throw new Error("AI provider is not configured.");
    let timer;
    const timeout = new Promise((_, reject) => { timer = setTimeout(() => reject(new Error("AI provider timed out.")), this.timeoutMs); });
    try {
      const raw = await Promise.race([this.provider.classify(complaint, { categories: this.categories }), timeout]);
      const parsed = typeof raw === "string" ? JSON.parse(raw) : raw;
      return validateClassificationResult(parsed, this.categories);
    } finally {
      clearTimeout(timer);
    }
  }
}

module.exports = { ProviderClassifier };
