"use strict";

// Lightweight local semantic representation. It recognizes common support synonyms
// and requires no network, model download, or API key.
const CONCEPTS = {
  payment: ["payment", "transaction", "deducted", "debited", "charged", "amount", "money"],
  failure: ["failed", "failure", "unsuccessful", "did not complete", "not completed"],
  refund: ["refund", "money back"],
  delivery: ["delivery", "delivered", "package", "courier", "shipment"],
  product: ["product", "item", "damaged", "defective", "wrong"],
  technical: ["app", "website", "error", "crash", "bug", "login"],
  account: ["account", "password", "profile", "locked", "blocked"],
};

class LocalEmbeddingService {
  async embed(text) {
    const normalized = String(text || "").toLowerCase();
    return Object.values(CONCEPTS).map((terms) => terms.some((term) => normalized.includes(term)) ? 1 : 0);
  }
}

function cosineSimilarity(left, right) {
  let dot = 0, leftMagnitude = 0, rightMagnitude = 0;
  for (let index = 0; index < left.length; index += 1) { dot += left[index] * right[index]; leftMagnitude += left[index] ** 2; rightMagnitude += right[index] ** 2; }
  return leftMagnitude && rightMagnitude ? dot / Math.sqrt(leftMagnitude * rightMagnitude) : 0;
}

module.exports = { LocalEmbeddingService, cosineSimilarity };
