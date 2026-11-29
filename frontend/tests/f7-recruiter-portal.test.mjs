import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import {
  canTransitionStatus,
  getAllowedNextStatuses,
  normalizeApplicationStatus,
} from "../src/lib/applicationStatus.ts";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const recruiterJobsPath = path.join(__dirname, "../src/app/dashboard/recruiter/jobs/page.tsx");
const recruiterCandidatesPath = path.join(__dirname, "../src/app/dashboard/recruiter/candidates/page.tsx");
const recruiterPipelinePath = path.join(__dirname, "../src/app/dashboard/recruiter/pipeline/page.tsx");

test("Phase F7: Application status transitions strictly adhere to PR #12 state machine", () => {
  // Test valid sequential transitions
  assert.equal(canTransitionStatus("new", "under_review"), true);
  assert.equal(canTransitionStatus("under_review", "shortlisted"), true);
  assert.equal(canTransitionStatus("shortlisted", "interviewing"), true);
  assert.equal(canTransitionStatus("interviewing", "offered"), true);
  assert.equal(canTransitionStatus("offered", "hired"), true);

  // Test rejection allowed at all active stages
  assert.equal(canTransitionStatus("new", "rejected"), true);
  assert.equal(canTransitionStatus("under_review", "rejected"), true);
  assert.equal(canTransitionStatus("shortlisted", "rejected"), true);
  assert.equal(canTransitionStatus("interviewing", "rejected"), true);
  assert.equal(canTransitionStatus("offered", "rejected"), true);

  // Test invalid skip transitions
  assert.equal(canTransitionStatus("new", "shortlisted"), false);
  assert.equal(canTransitionStatus("new", "hired"), false);
  assert.equal(canTransitionStatus("under_review", "hired"), false);
  assert.equal(canTransitionStatus("shortlisted", "hired"), false);

  // Test terminal states (no transitions allowed from hired or rejected)
  assert.deepEqual(getAllowedNextStatuses("hired"), []);
  assert.deepEqual(getAllowedNextStatuses("rejected"), []);
  assert.equal(canTransitionStatus("hired", "interviewing"), false);
  assert.equal(canTransitionStatus("rejected", "new"), false);

  // Test normalization
  assert.equal(normalizeApplicationStatus("screened"), "under_review");
  assert.equal(normalizeApplicationStatus("NEW"), "new");
});

test("Phase F7: Recruiter Jobs page includes editing, publish/close workflows, and skill requirements", () => {
  assert.ok(fs.existsSync(recruiterJobsPath), "Recruiter jobs page exists");
  const content = fs.readFileSync(recruiterJobsPath, "utf-8");

  // Verify Edit Job functionality
  assert.ok(content.includes("editingJobId"), "Tracks editing job ID");
  assert.ok(content.includes("handleOpenEditModal"), "Includes edit modal opener");
  assert.ok(content.includes("api.patch(`/jobs/${editingJobId}`"), "Calls PATCH /jobs/{id} when editing");

  // Verify Publish / Close workflows
  assert.ok(content.includes("handleStatusChange"), "Includes job status update handler");
  assert.ok(content.includes("Close"), "Has Close action for open jobs");
  assert.ok(content.includes("Publish"), "Has Publish action for draft jobs");

  // Verify Required vs Preferred skills in job form
  assert.ok(content.includes("skillRequiredInput"), "Supports toggling skill required flag");
  assert.ok(content.includes("(Required)"), "Labels required skills");
  assert.ok(content.includes("(Preferred)"), "Labels preferred skills");
});

test("Phase F7: Recruiter Candidates and Pipeline pages support evidence, notes, and explainability", () => {
  assert.ok(fs.existsSync(recruiterCandidatesPath), "Candidates page exists");
  assert.ok(fs.existsSync(recruiterPipelinePath), "Pipeline page exists");

  const candContent = fs.readFileSync(recruiterCandidatesPath, "utf-8");
  const pipeContent = fs.readFileSync(recruiterPipelinePath, "utf-8");

  // Verify Recruiter notes endpoint usage
  assert.ok(candContent.includes("/notes"), "Candidate page posts recruiter notes");
  assert.ok(pipeContent.includes("/notes"), "Pipeline page posts recruiter notes");

  // Verify Candidate Evidence inspection
  assert.ok(candContent.includes("evidence"), "Displays candidate evidence in candidate cards");
  assert.ok(pipeContent.includes("evidence"), "Displays candidate evidence in pipeline");

  // Verify explainability notice
  assert.ok(candContent.includes("Deterministic Match Index") || candContent.includes("Algorithmic"), "Includes match explanation");
  assert.ok(pipeContent.includes("Algorithmic Compatibility Index"), "Includes compatibility explanation");
});
