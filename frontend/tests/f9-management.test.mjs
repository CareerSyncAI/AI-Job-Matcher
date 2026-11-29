import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const profilePagePath = path.join(__dirname, "../src/app/dashboard/profile/page.tsx");
const resumePagePath = path.join(__dirname, "../src/app/dashboard/resume/page.tsx");
const applicationsPagePath = path.join(__dirname, "../src/app/dashboard/applications/page.tsx");

test("Phase F9: Profile page handles save validation and persistent user data", () => {
  assert.ok(fs.existsSync(profilePagePath), "Profile page exists");
  const content = fs.readFileSync(profilePagePath, "utf-8");

  // Verify profile PUT API call
  assert.ok(content.includes('api.put("/auth/profile"'), "Updates profile via PUT /auth/profile");
  assert.ok(content.includes("refreshUser"), "Synchronizes auth session state on profile update");
  assert.ok(content.includes("handleSaveProfile"), "Has profile save handler");

  // Verify skills array handling
  assert.ok(content.includes("handleAddSkill"), "Supports adding individual skill competencies");
  assert.ok(content.includes("handleRemoveSkill"), "Supports removing skill competencies");
});

test("Phase F9: Resume page supports multiple resume archives and active resume selection", () => {
  assert.ok(fs.existsSync(resumePagePath), "Resume page exists");
  const content = fs.readFileSync(resumePagePath, "utf-8");

  // Verify multiple resume state tracking
  assert.ok(content.includes("resumesList"), "Tracks list of uploaded resumes");
  assert.ok(content.includes("handleSelectResume"), "Has handler to switch active resume for analysis");
  assert.ok(content.includes("Uploaded Resumes Archive"), "Displays resume archive when multiple resumes exist");

  // Verify active resume selection
  assert.ok(content.includes("Set as Active"), "Allows setting specific resume as active");
});

test("Phase F9: Applications page displays complete history, dates, and navigation links", () => {
  assert.ok(fs.existsSync(applicationsPagePath), "Applications page exists");
  const content = fs.readFileSync(applicationsPagePath, "utf-8");

  // Verify date formatting safety
  assert.ok(content.includes("safeFormatDate"), "Safely formats application dates");
  assert.ok(content.includes("safeFormatDateTime"), "Safely formats status history timestamps");

  // Verify status labels
  assert.ok(content.includes("getApplicationStatusLabel"), "Uses standard application status labels");

  // Verify workflow links to Match Results and Resume Studio
  assert.ok(content.includes("match-results"), "Links to candidate match results");
  assert.ok(content.includes("/dashboard/resume"), "Links to AI Resume Studio for resume improvements");
});
