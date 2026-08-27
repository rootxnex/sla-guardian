"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { createAIService } = require("../service");
const { FallbackClassifier } = require("../classifier/fallback-classifier");
const { ProviderClassifier } = require("../classifier/provider-classifier");
const { ClassificationService } = require("../classifier/service");

const cases = [
  ["payment", "Money deducted but transaction failed"], ["product", "I received a damaged product"], ["delivery", "My package has not been delivered"],
  ["refund", "My refund is pending"], ["technical", "The app crashed with an error"], ["account", "My account is locked and I cannot reset password"],
];

for (const [expected, text] of cases) test(`fallback classifies ${expected}`, async () => {
  const result = await new FallbackClassifier().classify({ complaint_id: expected, title: text, description: "Please help." });
  assert.equal(result.category, expected);
  assert.equal(result.requires_review, false);
});

test("ambiguous input is safely marked for review", async () => {
  const result = await new FallbackClassifier().classify({ complaint_id: "CMP-OTHER", title: "Help", description: "Something seems unusual." });
  assert.deepEqual(result.category, "other"); assert.equal(result.requires_review, true);
});

test("invalid provider category falls back to deterministic classification", async () => {
  const provider = new ProviderClassifier({ classify: async () => ({ category: "invented", confidence: 1, reason: "no" }) });
  const service = new ClassificationService({ providerClassifier: provider, fallbackClassifier: new FallbackClassifier() });
  const result = await service.classify({ complaint_id: "CMP-1", title: "Payment failed", description: "Money deducted." });
  assert.equal(result.category, "payment");
});

test("provider errors and malformed JSON fall back safely", async () => {
  const complaint = { complaint_id: "CMP-2", title: "Refund pending", description: "Please return my money." };
  for (const response of [async () => { throw new Error("network unavailable"); }, async () => "{not valid JSON"]) {
    const provider = new ProviderClassifier({ classify: response });
    const service = new ClassificationService({ providerClassifier: provider, fallbackClassifier: new FallbackClassifier() });
    assert.equal((await service.classify(complaint)).category, "refund");
  }
});

test("possible duplicate is found and unrelated complaint is excluded", async () => {
  const ai = createAIService();
  const result = await ai.analyzeComplaint({ complaint_id: "CMP-NEW", title: "Account debited but transaction did not complete", description: "My payment failed." }, [
    { complaint_id: "CMP-101", title: "Money was deducted but my payment failed", description: "Transaction unsuccessful." },
    { complaint_id: "CMP-102", title: "My delivery is late", description: "Package has not arrived." },
  ]);
  assert.equal(result.duplicate_candidates[0].complaint_id, "CMP-101");
  assert.equal(result.duplicate_candidates.some((item) => item.complaint_id === "CMP-102"), false);
  assert.equal(result.department_recommendation.department, "Payments Department");
});

test("three similar complaints form a possible emerging issue", async () => {
  const ai = createAIService();
  const complaints = [
    { complaint_id: "A", title: "Payment failed after money was deducted", description: "Transaction failed" },
    { complaint_id: "B", title: "Account debited but transaction unsuccessful", description: "Payment did not complete" },
    { complaint_id: "C", title: "Payment gateway charged me and order failed", description: "Amount deducted" },
  ];
  const clusters = await ai.findPossibleIncidents(complaints, { A: { category: "payment" }, B: { category: "payment" }, C: { category: "payment" } });
  assert.equal(clusters.length, 1); assert.equal(clusters[0].category, "payment"); assert.equal(clusters[0].complaint_count, 3);
});
