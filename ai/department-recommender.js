"use strict";

const { DEFAULT_DEPARTMENTS } = require("./config/categories");
const { validateDepartmentRecommendation } = require("./schemas/models");

function recommendDepartment(classification, departments = DEFAULT_DEPARTMENTS) {
  const department = departments[classification.category] || departments.other;
  return validateDepartmentRecommendation({ department, confidence: 1, reason: `${classification.category} complaints are routed to ${department}.` });
}

module.exports = { recommendDepartment };
