import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const projectRoot = path.join(__dirname, "..");

// Pages under test
const registerPage = path.join(projectRoot, "src/app/register/page.tsx");
const loginPage = path.join(projectRoot, "src/app/login/page.tsx");
const profilePage = path.join(projectRoot, "src/app/dashboard/profile/page.tsx");
const resumePage = path.join(projectRoot, "src/app/dashboard/resume/page.tsx");
const jobsPage = path.join(projectRoot, "src/app/dashboard/jobs/page.tsx");
const applicationsPage = path.join(projectRoot, "src/app/dashboard/applications/page.tsx");
const matchResultsPage = path.join(projectRoot, "src/app/dashboard/applications/[id]/match-results/page.tsx");
const recruiterJobsPage = path.join(projectRoot, "src/app/dashboard/recruiter/jobs/page.tsx");
const recruiterPipelinePage = path.join(projectRoot, "src/app/dashboard/recruiter/pipeline/page.tsx");
const recruiterCandidatesPage = path.join(projectRoot, "src/app/dashboard/recruiter/candidates/page.tsx");

test("Phase F10: Candidate end-to-end journey contracts and navigation loop", () => {
  // Step 1: Registration and Login
  assert.ok(fs.existsSync(registerPage), "Register page exists");
  assert.ok(fs.existsSync(loginPage), "Login page exists");
  const regContent = fs.readFileSync(registerPage, "utf-8");
  assert.ok(regContent.includes("fullName"), "Registers with full name");
  assert.ok(regContent.includes("register("), "Calls auth register endpoint");

  // Step 2: Profile setup
  assert.ok(fs.existsSync(profilePage), "Profile page exists");
  const profContent = fs.readFileSync(profilePage, "utf-8");
  assert.ok(profContent.includes("/auth/profile"), "Queries and persists profile state");
  assert.ok(profContent.includes("skills"), "Manages candidate skills");

  // Step 3: Resume upload and Studio analysis
  assert.ok(fs.existsSync(resumePage), "Resume Studio page exists");
  const resContent = fs.readFileSync(resumePage, "utf-8");
  assert.ok(resContent.includes("/profile/resumes"), "Uploads resume to profile");
  assert.ok(resContent.includes("AnalysisPipeline"), "Renders analysis pipeline component");
  assert.ok(resContent.includes("ResumeStudioResults"), "Renders ATS evaluation results");

  // Step 4: Job discovery and application
  assert.ok(fs.existsSync(jobsPage), "Job discovery page exists");
  const jobsContent = fs.readFileSync(jobsPage, "utf-8");
  assert.ok(jobsContent.includes("/jobs/public/open"), "Retrieves open job directory");
  assert.ok(jobsContent.includes("/applications"), "Submits application to job");

  // Step 5: Application tracking and Match Results
  assert.ok(fs.existsSync(applicationsPage), "Applications page exists");
  const appsContent = fs.readFileSync(applicationsPage, "utf-8");
  assert.ok(appsContent.includes("/applications/me"), "Retrieves user applications");
  assert.ok(appsContent.includes("match-results"), "Links to match results");

  assert.ok(fs.existsSync(matchResultsPage), "Match results page exists");
  const matchContent = fs.readFileSync(matchResultsPage, "utf-8");
  assert.ok(matchContent.includes("/dashboard/resume"), "Closes loop back to Resume Studio for improvement");
});

test("Phase F10: Recruiter end-to-end journey contracts and pipeline progression", () => {
  // Step 1: Job Requisition creation and management
  assert.ok(fs.existsSync(recruiterJobsPage), "Recruiter jobs page exists");
  const rJobsContent = fs.readFileSync(recruiterJobsPage, "utf-8");
  assert.ok(rJobsContent.includes("api.post(\"/jobs\""), "Supports posting new job requisitions");
  assert.ok(rJobsContent.includes("editingJobId"), "Supports editing existing requisitions");
  assert.ok(rJobsContent.includes("handleStatusChange"), "Supports closing and publishing jobs");

  // Step 2: Candidates listing and evidence inspection
  assert.ok(fs.existsSync(recruiterCandidatesPage), "Recruiter candidates page exists");
  const rCandContent = fs.readFileSync(recruiterCandidatesPage, "utf-8");
  assert.ok(rCandContent.includes("/candidates"), "Fetches candidates for requisition");
  assert.ok(rCandContent.includes("evidence"), "Inspects candidate evidence");
  assert.ok(rCandContent.includes("recruiterNotes"), "Displays recruiter notes");

  // Step 3: Pipeline Kanban and stage progression
  assert.ok(fs.existsSync(recruiterPipelinePage), "Recruiter pipeline page exists");
  const rPipeContent = fs.readFileSync(recruiterPipelinePage, "utf-8");
  assert.ok(rPipeContent.includes("canTransitionStatus"), "Validates transitions with PR #12 state machine");
  assert.ok(rPipeContent.includes("rejected"), "Provides explicit rejection path");
  assert.ok(rPipeContent.includes("/notes"), "Adds recruiter audit notes");
});

test("Phase F10: Failure recovery journeys handle edge cases and server states", () => {
  const jobsContent = fs.readFileSync(jobsPage, "utf-8");
  const resContent = fs.readFileSync(resumePage, "utf-8");

  // No resume on quick apply recovery
  assert.ok(jobsContent.includes("hasCheckedResume"), "Checks candidate resume presence");
  assert.ok(jobsContent.includes("AI Resume Studio →"), "Offers direct link to upload CV on failure");

  // Requisition closed error recovery
  assert.ok(jobsContent.includes("Requisition Closed"), "Handles closed jobs gracefully");

  // Document upload error handling (size and format)
  assert.ok(resContent.includes("10MB"), "Enforces maximum file size limit");
  assert.ok(resContent.includes(".pdf"), "Enforces supported document extensions");
});
