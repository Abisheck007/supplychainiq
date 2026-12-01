import type { EvaluationRunRequest, EvaluationType, Gate } from "../../services/evaluations";

export const TYPE_LABELS: Record<EvaluationType, string> = {
  answer: "Answer", rag: "RAG", agent: "Agent", workflow: "Workflow", business: "Business",
};
export const TYPE_DESCRIPTION: Record<EvaluationType, string> = {
  answer: "Compare an expected answer with an actual answer using exact match and token overlap.",
  rag: "Compare query and answer text with supplied retrieval contexts using lexical overlap.",
  agent: "Compare expected and reported agent selection, tool set and execution outcome.",
  workflow: "Compare expected and completed steps; recorded failed steps incur a penalty.",
  business: "Compare expected conditions with values in the supplied result object.",
};
export type EvidenceFields = Record<string, string>;
export function typeLabel(kind: string): string {
  return Object.prototype.hasOwnProperty.call(TYPE_LABELS, kind) ? TYPE_LABELS[kind as EvaluationType] : "Other / legacy";
}
export function scoreText(value: unknown): string {
  return typeof value === "number" && Number.isFinite(value) && value >= 0 && value <= 1
    ? `${(value * 100).toFixed(2)}%` : "—";
}
export function gateLabel(gate: Gate): string {
  return gate === "passed" ? "Pass" : gate === "failed" ? "Fail" : "Unknown";
}
export function gateFrom(value: unknown): Gate {
  return value === true ? "passed" : value === false ? "failed" : "unknown";
}
export function dateTime(value: string | undefined): string {
  if (!value) return "—";
  // Older MongoDB detail responses can serialize UTC timestamps without an offset.
  const normalized = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?$/.test(value) ? `${value}Z` : value;
  const date = new Date(normalized);
  return Number.isNaN(date.getTime()) ? "—" : new Intl.DateTimeFormat("en-IN", {dateStyle:"medium", timeStyle:"short"}).format(date);
}
export function errorMessage(error: unknown): string {
  const message = error instanceof Error ? error.message : "Request failed";
  return message.includes("[object Object]") ? "Request validation failed. Check the entered evidence." : message;
}
const lines = (value: string) => value.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
function requireText(value: string, label: string) {
  if (!value.trim()) throw new Error(`${label} is required.`);
  return value.trim();
}
function jsonObject(text: string, label: string): Record<string, unknown> {
  let result: unknown;
  try { result = JSON.parse(text); } catch { throw new Error(`${label} must be valid JSON.`); }
  if (result === null || typeof result !== "object" || Array.isArray(result)) throw new Error(`${label} must be a JSON object.`);
  // JSON.parse can produce Infinity for exponent overflow, and very large
  // integers lose precision in JavaScript before the request reaches Python.
  const pending: unknown[] = [result];
  while (pending.length) {
    const item = pending.pop();
    if (typeof item === "number" && (!Number.isFinite(item) || (Number.isInteger(item) && !Number.isSafeInteger(item)))) {
      throw new Error(`${label} contains a number outside the browser's safe numeric range. Use a string for large identifiers.`);
    }
    if (item !== null && typeof item === "object") {
      for (const child of Object.values(item)) pending.push(child);
    }
  }
  return result as Record<string, unknown>;
}
export function buildEvaluationRequest(kind: EvaluationType, fields: EvidenceFields): EvaluationRunRequest {
  const value = (key: string) => fields[key] ?? "";
  let data: Record<string, unknown>;
  switch (kind) {
    case "answer":
      data = { expected_answer: requireText(value("expected_answer"), "Expected answer"), actual_answer: value("actual_answer") };
      break;
    case "rag":
      data = { query: requireText(value("query"), "Query"), answer: value("answer"), contexts: lines(value("contexts")) };
      break;
    case "agent":
      if (!["true", "false"].includes(value("success"))) throw new Error("Select the reported execution outcome.");
      data = { expected_agent: requireText(value("expected_agent"), "Expected agent"), actual_agent: value("actual_agent").trim(), expected_tools: lines(value("expected_tools")), actual_tools: lines(value("actual_tools")), success: value("success") === "true" };
      break;
    case "workflow": {
      const expected = lines(value("expected_steps"));
      if (!expected.length) throw new Error("Enter at least one expected step.");
      data = { expected_steps: expected, completed_steps: lines(value("completed_steps")), failed_steps: lines(value("failed_steps")) };
      break;
    }
    case "business": {
      const expected = jsonObject(value("expected_conditions"), "Expected conditions");
      if (!Object.keys(expected).length) throw new Error("Enter at least one expected condition.");
      data = { expected_conditions: expected, result: jsonObject(value("result"), "Actual result") };
      break;
    }
  }
  return { evaluation_type: kind, data };
}
