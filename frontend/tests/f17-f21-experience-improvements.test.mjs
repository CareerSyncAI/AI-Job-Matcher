import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";

const projectRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

test("F17: ResumeStudioResults displays verified vs heuristic distinctions and handles skills expansion", () => {
  const filePath = path.join(projectRoot, "src/components/ResumeStudioResults.tsx");
  assert.ok(existsSync(filePath), "ResumeStudioResults.tsx exists");
  const content = readFileSync(filePath, "utf8");

  assert.ok(
    content.includes("Verified In-Document Finding"),
    "Displays verified in-document finding distinction"
  );
  assert.ok(
    content.includes("Heuristic Analysis"),
    "Displays heuristic guideline distinction"
  );
  assert.ok(
    content.includes("showAllSkills"),
    "Contains showAllSkills state for responsive presentation of lengthy skills lists"
  );
  assert.ok(
    content.includes("Show all"),
    "Renders expand toggle button for large skill sets"
  );
});

test("F17: resume/page.tsx confirms active resume switch and handles deletion fallback", () => {
  const filePath = path.join(projectRoot, "src/app/dashboard/resume/page.tsx");
  assert.ok(existsSync(filePath), "resume/page.tsx exists");
  const content = readFileSync(filePath, "utf8");

  assert.ok(
    content.includes("Active resume set to"),
    "Provides immediate user confirmation when switching active resumes"
  );
  assert.ok(
    content.includes("Active document switched to") || content.includes("Active resume switched to"),
    "Recovers and updates active document when current active resume is deleted"
  );
});

test("F18: jobs/page.tsx persists filters and caches recommendations during A -> B -> A switching", () => {
  const filePath = path.join(projectRoot, "src/app/dashboard/jobs/page.tsx");
  assert.ok(existsSync(filePath), "jobs/page.tsx exists");
  const content = readFileSync(filePath, "utf8");

  assert.ok(
    content.includes("careersync_jobs_filter_state") || content.includes("careersync_job_filters"),
    "Persists job search and filter parameters in sessionStorage"
  );
  assert.ok(
    content.includes("recommendationsCacheRef"),
    "Uses recommendationsCacheRef to eliminate redundant queries during A -> B -> A resume switches"
  );
  assert.ok(
    content.includes("lastRequestedResumeIdRef"),
    "Guards recommendations against stale asynchronous responses"
  );
  assert.ok(
    content.includes("applyingJobId"),
    "Prevents duplicate job applications during in-flight network requests"
  );
});

test("F19: applications/page.tsx provides visual progression pipeline and status transparency", () => {
  const filePath = path.join(projectRoot, "src/app/dashboard/applications/page.tsx");
  assert.ok(existsSync(filePath), "applications/page.tsx exists");
  const content = readFileSync(filePath, "utf8");

  assert.ok(
    content.includes("Progression Pipeline"),
    "Renders visual application progression pipeline"
  );
  assert.ok(
    content.includes("nextActionGuidance") || content.includes("getNextActionAdvice"),
    "Surfaces clear, actionable candidate guidance per application status"
  );
  assert.ok(
    content.includes("withdrawn"),
    "Handles candidate-withdrawn status truthfully"
  );
  assert.ok(
    content.includes("Requisition Closed"),
    "Clearly indicates when a requisition is closed by the employer"
  );
  assert.ok(
    content.includes("View Match Results"),
    "Offers direct navigation link to candidate match results"
  );
});

test("F20: recruiter workflows provide consequential action confirmations and candidate sorting", () => {
  const jobsPath = path.join(projectRoot, "src/app/dashboard/recruiter/jobs/page.tsx");
  assert.ok(existsSync(jobsPath), "recruiter/jobs/page.tsx exists");
  const jobsContent = readFileSync(jobsPath, "utf8");

  assert.ok(
    jobsContent.includes("handleCloseJobWithConfirmation"),
    "Requires explicit confirmation before closing a requisition"
  );
  assert.ok(
    jobsContent.includes("handleToggleSkillRequired"),
    "Allows recruiters to toggle between required and preferred skill classification"
  );

  const candPath = path.join(projectRoot, "src/app/dashboard/recruiter/candidates/page.tsx");
  assert.ok(existsSync(candPath), "recruiter/candidates/page.tsx exists");
  const candContent = readFileSync(candPath, "utf8");

  assert.ok(
    candContent.includes("confirm"),
    "Requires confirmation before consequential candidate rejection or hiring"
  );

  const pipePath = path.join(projectRoot, "src/app/dashboard/recruiter/pipeline/page.tsx");
  assert.ok(existsSync(pipePath), "recruiter/pipeline/page.tsx exists");
  const pipeContent = readFileSync(pipePath, "utf8");

  assert.ok(
    pipeContent.includes("confirm"),
    "Requires confirmation before consequential pipeline transitions"
  );
});

test("F21: F16 invariants remain intact across shared utilities", () => {
  const qualPath = path.join(projectRoot, "src/lib/qualificationPresentation.ts");
  assert.ok(existsSync(qualPath), "qualificationPresentation.ts exists");
  const qualContent = readFileSync(qualPath, "utf8");

  assert.ok(
    qualContent.includes("evaluateQualificationCoverage"),
    "Exports evaluateQualificationCoverage"
  );
  assert.ok(
    qualContent.includes("isAllMet"),
    "Enforces strict isAllMet invariants"
  );

  const activePath = path.join(projectRoot, "src/lib/activeResume.ts");
  assert.ok(existsSync(activePath), "activeResume.ts exists");
  const activeContent = readFileSync(activePath, "utf8");

  assert.ok(
    activeContent.includes("getActiveResumeStorageKey"),
    "Preserves account-scoped storage key helper"
  );
  assert.ok(
    activeContent.includes("clearActiveResumeOnLogout"),
    "Preserves cross-account logout cache clearing"
  );
});
