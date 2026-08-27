"use strict";

const DEFAULT_CATEGORIES = Object.freeze([
  "payment", "product", "delivery", "refund", "technical", "account", "other",
]);

const DEFAULT_DEPARTMENTS = Object.freeze({
  payment: "Payments Department",
  product: "Product Support",
  delivery: "Logistics Department",
  refund: "Refunds / Finance Department",
  technical: "Technical Support",
  account: "Account Support",
  other: "General Support",
});

// Rules are deliberately visible and editable: this is the offline fallback, not a hidden model.
const DEFAULT_KEYWORDS = Object.freeze({
  payment: ["money deducted", "amount deducted", "account debited", "payment failed", "transaction failed", "charged", "debited", "transaction"],
  product: ["damaged product", "wrong product", "defective", "broken item", "product quality", "item received"],
  delivery: ["not delivered", "delivery delayed", "delivery late", "package", "courier", "shipment", "tracking"],
  refund: ["refund not received", "refund pending", "refund delayed", "refund", "money back"],
  technical: ["app crash", "app crashed", "error message", "website", "login error", "bug", "technical issue", "not working"],
  account: ["account locked", "account blocked", "reset password", "password", "profile", "account access"],
  other: [],
});

const DEFAULT_THRESHOLDS = Object.freeze({
  minimumClassificationConfidence: 0.55,
  duplicateSimilarity: 0.72,
  incidentSimilarity: 0.68,
  minimumIncidentComplaints: 3,
});

module.exports = { DEFAULT_CATEGORIES, DEFAULT_DEPARTMENTS, DEFAULT_KEYWORDS, DEFAULT_THRESHOLDS };
