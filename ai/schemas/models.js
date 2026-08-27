"use strict";

const { DEFAULT_CATEGORIES } = require("../config/categories");

function isPlainObject(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function assert(condition, message) {
  if (!condition) throw new TypeError(message);
}

function validateComplaintInput(input) {
  assert(isPlainObject(input), "ComplaintInput must be an object.");
  assert(typeof input.complaint_id === "string" && input.complaint_id.trim(), "complaint_id must be a non-empty string.");
  assert(typeof input.title === "string", "title must be a string.");
  assert(typeof input.description === "string", "description must be a string.");
  if (input.category != null) assert(typeof input.category === "string", "category must be a string or null.");
  return { complaint_id: input.complaint_id.trim(), title: input.title.trim(), description: input.description.trim(), location: input.location ?? null, category: input.category ?? null };
}

function validateClassificationResult(result, categories = DEFAULT_CATEGORIES) {
  assert(isPlainObject(result), "ClassificationResult must be an object.");
  assert(categories.includes(result.category), "classification category is not configured.");
  assert(Number.isFinite(result.confidence) && result.confidence >= 0 && result.confidence <= 1, "classification confidence must be between 0 and 1.");
  assert(typeof result.reason === "string" && result.reason.trim(), "classification reason must be a non-empty string.");
  return { category: result.category, confidence: result.confidence, reason: result.reason.trim(), requires_review: Boolean(result.requires_review) };
}

function validateDepartmentRecommendation(result) {
  assert(isPlainObject(result), "DepartmentRecommendation must be an object.");
  assert(typeof result.department === "string" && result.department.trim(), "department must be a non-empty string.");
  assert(Number.isFinite(result.confidence) && result.confidence >= 0 && result.confidence <= 1, "department confidence must be between 0 and 1.");
  assert(typeof result.reason === "string" && result.reason.trim(), "department reason must be a non-empty string.");
  return { department: result.department.trim(), confidence: result.confidence, reason: result.reason.trim() };
}

function validateDuplicateCandidate(result) {
  assert(isPlainObject(result) && typeof result.complaint_id === "string", "duplicate candidate requires complaint_id.");
  assert(Number.isFinite(result.similarity) && result.similarity >= 0 && result.similarity <= 1, "duplicate similarity must be between 0 and 1.");
  assert(typeof result.reason === "string" && result.reason.trim(), "duplicate reason must be a non-empty string.");
  return { complaint_id: result.complaint_id, similarity: result.similarity, reason: result.reason.trim() };
}

module.exports = { validateComplaintInput, validateClassificationResult, validateDepartmentRecommendation, validateDuplicateCandidate };
