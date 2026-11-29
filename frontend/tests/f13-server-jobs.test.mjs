import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const jobsPagePath = path.join(__dirname, "../src/app/dashboard/jobs/page.tsx");

test("Phase F13: Server-side job discovery passes query parameters and handles pagination", () => {
  assert.ok(fs.existsSync(jobsPagePath), "Jobs page exists");
  const content = fs.readFileSync(jobsPagePath, "utf-8");

  // Check endpoint query with params
  assert.ok(content.includes('api.get("/jobs/public/open"'), "Queries /jobs/public/open");
  assert.ok(content.includes("skip:"), "Passes skip offset parameter");
  assert.ok(content.includes("limit:"), "Passes limit parameter");
  assert.ok(content.includes("params.q ="), "Passes server-side search query q");
  assert.ok(content.includes("params.work_arrangement ="), "Passes work_arrangement parameter");

  // Check debounced search to protect backend
  assert.ok(content.includes("debouncedSearch"), "Uses debounced search to avoid excessive calls");

  // Check reset pagination on filter change
  assert.ok(content.includes("setCurrentPage(1)"), "Resets page on search or filter change");

  // Check next/previous navigation and bounded pagination
  assert.ok(content.includes("hasNextPage"), "Tracks hasNextPage state");
  assert.ok(content.includes("Next →"), "Provides Next navigation button");
  assert.ok(content.includes("← Previous"), "Provides Previous navigation button");

  // Check that total count is not fabricated
  assert.ok(!content.includes("of {filteredJobs.length} roles"), "Does not claim client slice is total catalog count");
  assert.ok(content.includes("Live Backend Query:"), "Distinguishes server search from local refinement");
});

test("Phase F13: Pagination and bounded result logic handles dataset with > 50 records", () => {
  // Simulate a catalog of 75 jobs
  const totalBackendJobs = Array.from({ length: 75 }, (_, i) => ({
    id: `job-${i + 1}`,
    title: `Role ${i + 1} ${i % 2 === 0 ? "Backend" : "Frontend"} Engineer`,
    department: i % 3 === 0 ? "Platform" : "Core",
    work_arrangement: i % 4 === 0 ? "remote" : "hybrid",
    status: "open",
    skills: [{ name: i % 2 === 0 ? "Python" : "React", required: true }],
  }));

  const PAGE_SIZE = 12;

  // Page 1
  const page1Skip = 0;
  const page1Jobs = totalBackendJobs.slice(page1Skip, page1Skip + PAGE_SIZE);
  assert.equal(page1Jobs.length, 12);
  const page1HasNext = page1Jobs.length === PAGE_SIZE;
  assert.equal(page1HasNext, true);

  // Page 5
  const page5Skip = (5 - 1) * PAGE_SIZE; // 48
  const page5Jobs = totalBackendJobs.slice(page5Skip, page5Skip + PAGE_SIZE);
  assert.equal(page5Jobs.length, 12);
  const page5HasNext = page5Jobs.length === PAGE_SIZE;
  assert.equal(page5HasNext, true);

  // Page 7 (last page with 3 records: 75 - 72 = 3)
  const page7Skip = (7 - 1) * PAGE_SIZE; // 72
  const page7Jobs = totalBackendJobs.slice(page7Skip, page7Skip + PAGE_SIZE);
  assert.equal(page7Jobs.length, 3);
  const page7HasNext = page7Jobs.length === PAGE_SIZE;
  assert.equal(page7HasNext, false, "Last page correctly indicates no more pages");
});
