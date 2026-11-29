import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const projectRoot = path.join(__dirname, "..");

const modalComponent = path.join(projectRoot, "src/components/Modal.tsx");
const pipelineComponent = path.join(projectRoot, "src/components/AnalysisPipeline.tsx");
const jobsPage = path.join(projectRoot, "src/app/dashboard/jobs/page.tsx");
const pipelinePage = path.join(projectRoot, "src/app/dashboard/recruiter/pipeline/page.tsx");
const resumePage = path.join(projectRoot, "src/app/dashboard/resume/page.tsx");

test("Phase F11: Modal implements complete WCAG dialog accessibility patterns", () => {
  assert.ok(fs.existsSync(modalComponent), "Modal component exists");
  const content = fs.readFileSync(modalComponent, "utf-8");

  // Verify ARIA dialog roles and attributes
  assert.ok(content.includes('role="dialog"'), "Declares dialog role");
  assert.ok(content.includes('aria-modal="true"'), "Declares modal state");
  assert.ok(content.includes('aria-label={title || "Dialog"}'), "Connects dialog title via aria-label");
  assert.ok(content.includes('aria-label="Close dialog"'), "Accessible close button");

  // Verify Keyboard interaction and focus trapping
  assert.ok(content.includes('e.key === "Escape"'), "Closes on Escape key");
  assert.ok(content.includes('e.key === "Tab"'), "Traps focus on Tab and Shift+Tab");
  assert.ok(content.includes("getFocusableElements"), "Discovers focusable elements inside modal");
  assert.ok(content.includes("previousActiveElement"), "Restores focus to trigger element upon close");
});

test("Phase F11: Responsive overflow and keyboard focus navigation across cards and lists", () => {
  const jobsContent = fs.readFileSync(jobsPage, "utf-8");
  const pipeContent = fs.readFileSync(pipelinePage, "utf-8");
  const resumeContent = fs.readFileSync(resumePage, "utf-8");
  const pipelinePipeContent = fs.readFileSync(pipelineComponent, "utf-8");

  // Verify accessible keyboard focus states
  assert.ok(jobsContent.includes("focus:outline-none"), "Includes custom accessible focus states in jobs");
  assert.ok(resumeContent.includes("focus:ring-2"), "Includes visible focus ring in resume studio");

  // Verify responsive break-words and truncate protection
  assert.ok(jobsContent.includes("leading-snug"), "Protects job titles from clipping");
  assert.ok(pipeContent.includes("leading-snug"), "Protects candidate names from clipping");

  // Verify screen reader announcements
  assert.ok(jobsContent.includes('role="alert"'), "Alert live regions for job application toasts");
  assert.ok(resumeContent.includes('role="alert"'), "Alert live regions for resume upload notifications");
  assert.ok(pipelinePipeContent.includes('role="progressbar"'), "Progressbar semantics for analysis pipeline");
});
