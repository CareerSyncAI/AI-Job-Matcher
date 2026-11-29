import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const rootDir = path.resolve(__dirname, "..");

test("B28: applicationStatus.ts defines withdrawn status and terminal transition", async () => {
  const filePath = path.join(rootDir, "src", "lib", "applicationStatus.ts");
  const content = fs.readFileSync(filePath, "utf-8");

  assert.ok(content.includes('"withdrawn"'), "ApplicationStatus must include 'withdrawn'");
  assert.ok(content.includes('withdrawn: "Withdrawn"'), "APPLICATION_STATUS_LABELS must map withdrawn to 'Withdrawn'");
  assert.ok(content.includes("withdrawn: []"), "ALLOWED_APPLICATION_TRANSITIONS must declare withdrawn as terminal");
});

test("B28: Recruiter Pipeline includes Withdrawn column in kanban STAGES", async () => {
  const filePath = path.join(rootDir, "src", "app", "dashboard", "recruiter", "pipeline", "page.tsx");
  const content = fs.readFileSync(filePath, "utf-8");

  assert.ok(
    content.includes('key: "withdrawn"') && content.includes('title: "Withdrawn"'),
    "Recruiter pipeline STAGES must include Withdrawn column"
  );
});

test("B28: Candidate Applications page implements withdrawal workflow and uses B25 metadata", async () => {
  const filePath = path.join(rootDir, "src", "app", "dashboard", "applications", "page.tsx");
  const content = fs.readFileSync(filePath, "utf-8");

  // 1. Withdrawal action button
  assert.ok(
    content.includes("Withdraw"),
    "Applications page must render a Withdraw action"
  );

  // 2. Withdrawal eligibility
  assert.ok(
    content.includes('s !== "withdrawn"') &&
    content.includes('s !== "rejected"') &&
    content.includes('s !== "hired"'),
    "Applications page must guard withdrawal eligibility against terminal states"
  );

  // 3. Confirmation modal
  assert.ok(
    content.includes("Modal") && content.includes("Confirm Withdrawal"),
    "Applications page must confirm before withdrawal using Modal"
  );

  // 4. Endpoint consumption
  assert.ok(
    content.includes("`/applications/${appId}/withdraw`"),
    "Applications page must call POST /applications/{id}/withdraw"
  );

  // 5. Uses B25 metadata optimization
  assert.ok(
    content.includes("app.job_title"),
    "Applications page must consume backend-provided job metadata without redundant lookups"
  );
});
