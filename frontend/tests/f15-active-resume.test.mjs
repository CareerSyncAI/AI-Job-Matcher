import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const ROOT = path.resolve(import.meta.dirname, "..");

test("F15.1: activeResume.ts helper exports expected functions and handles SSR safely", () => {
  const helperPath = path.join(ROOT, "src", "lib", "activeResume.ts");
  assert.ok(fs.existsSync(helperPath), "activeResume.ts exists");
  const content = fs.readFileSync(helperPath, "utf8");

  assert.ok(content.includes("export function getActiveResumeId"), "Exports getActiveResumeId");
  assert.ok(content.includes("export function setActiveResumeId"), "Exports setActiveResumeId");
  assert.ok(content.includes("export function resolveActiveResume"), "Exports resolveActiveResume");
  assert.ok(content.includes("export function onActiveResumeChange"), "Exports onActiveResumeChange");
  assert.ok(content.includes('typeof window === "undefined"'), "Guards against SSR window access");
});

test("F15.1: jobs/page.tsx integrates resolveActiveResume, onActiveResumeChange, and explicit resume_id", () => {
  const jobsPath = path.join(ROOT, "src", "app", "dashboard", "jobs", "page.tsx");
  const content = fs.readFileSync(jobsPath, "utf8");

  assert.ok(
    content.includes('from "@/lib/activeResume"'),
    "jobs/page.tsx imports from @/lib/activeResume"
  );
  assert.ok(
    content.includes("resolveActiveResume(resumeList)"),
    "jobs/page.tsx resolves active resume from list"
  );
  assert.ok(
    content.includes("onActiveResumeChange"),
    "jobs/page.tsx subscribes to active resume changes"
  );
  assert.ok(
    content.includes("resume_id: activeResume.id"),
    "jobs/page.tsx passes explicit resume_id to /jobs/recommendations"
  );
});

test("F15.1: resume/page.tsx persists active resume selection on load, select, and upload", () => {
  const resumePath = path.join(ROOT, "src", "app", "dashboard", "resume", "page.tsx");
  const content = fs.readFileSync(resumePath, "utf8");

  assert.ok(
    content.includes('from "@/lib/activeResume"'),
    "resume/page.tsx imports from @/lib/activeResume"
  );
  assert.ok(
    content.includes("resolveActiveResume(list)"),
    "resume/page.tsx uses resolveActiveResume on load"
  );
  assert.ok(
    content.includes("setActiveResumeId(record.id)"),
    "resume/page.tsx persists selected resume ID"
  );
  assert.ok(
    content.includes("setActiveResumeId(uploadedRecord.id)"),
    "resume/page.tsx persists newly uploaded resume ID"
  );
});

test("F15.1: auth.tsx clears active resume selection on logout", () => {
  const authPath = path.join(ROOT, "src", "lib", "auth.tsx");
  const content = fs.readFileSync(authPath, "utf8");

  assert.ok(
    content.includes('from "@/lib/activeResume"'),
    "auth.tsx imports from @/lib/activeResume"
  );
  assert.ok(
    content.includes("setActiveResumeId(null)"),
    "auth.tsx clears active resume ID on logout"
  );
});
