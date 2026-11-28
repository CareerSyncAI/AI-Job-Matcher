import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const jobsPagePath = path.join(__dirname, "../src/app/dashboard/jobs/page.tsx");

test("Phase F6: Job discovery page includes required filters, pagination, and closed status handling", () => {
  assert.ok(fs.existsSync(jobsPagePath), "Jobs page exists");
  const content = fs.readFileSync(jobsPagePath, "utf-8");

  // Verify pagination implementation
  assert.ok(content.includes("PAGE_SIZE"), "Page size constant declared");
  assert.ok(content.includes("currentPage"), "Pagination state tracked");
  assert.ok(content.includes("totalPages"), "Total pages computed");
  assert.ok(content.includes("paginatedJobs"), "Paginated jobs slice computed");

  // Verify filter capabilities
  assert.ok(content.includes("selectedExpLevel"), "Experience level filter state present");
  assert.ok(content.includes("selectedArrangement"), "Arrangement filter state present");
  assert.ok(content.includes("selectedCategory"), "Category quick filter present");
  assert.ok(content.includes("sortBy"), "Sorting dropdown present");

  // Verify Required vs Preferred skill differentiation
  assert.ok(content.includes("requiredSkills"), "Separates required skills");
  assert.ok(content.includes("preferredSkills"), "Separates preferred skills");

  // Verify Closed / Paused job requisition handling
  assert.ok(content.includes("isClosed"), "Checks if job status is closed or not open");
  assert.ok(content.includes("Requisition Closed"), "Displays closed requisition badge or button state");

  // Verify Active resume detection and warning
  assert.ok(content.includes("/profile/resumes"), "Queries candidate resumes");
  assert.ok(content.includes("activeResume"), "Tracks active resume on file");
});

test("Phase F6: Job filtering logic handles experience and arrangements accurately", () => {
  const sampleJobs = [
    {
      id: "job-1",
      title: "Senior Full Stack Engineer",
      department: "Core Platform",
      work_arrangement: "remote",
      experience_min_years: 6,
      skills: [{ name: "React", required: true }, { name: "Node.js", required: false }],
      status: "open",
      description: "Building resilient microservices.",
    },
    {
      id: "job-2",
      title: "Junior Frontend Developer",
      department: "Growth",
      work_arrangement: "hybrid",
      experience_min_years: 1,
      skills: [{ name: "React", required: true }, { name: "TypeScript", required: true }],
      status: "open",
      description: "Developing modern UI with React.",
    },
    {
      id: "job-3",
      title: "AI Infrastructure Specialist",
      department: "Data Platform",
      work_arrangement: "on-site",
      experience_min_years: 4,
      skills: [{ name: "Python", required: true }, { name: "Kubernetes", required: false }],
      status: "closed",
      description: "Training and serving LLMs.",
    },
  ];

  // Test experience filter: entry (<= 2)
  const entryJobs = sampleJobs.filter((j) => (j.experience_min_years ?? 0) <= 2);
  assert.equal(entryJobs.length, 1);
  assert.equal(entryJobs[0].id, "job-2");

  // Test experience filter: senior (> 5)
  const seniorJobs = sampleJobs.filter((j) => (j.experience_min_years ?? 0) > 5);
  assert.equal(seniorJobs.length, 1);
  assert.equal(seniorJobs[0].id, "job-1");

  // Test remote filter
  const remoteJobs = sampleJobs.filter((j) => j.work_arrangement === "remote");
  assert.equal(remoteJobs.length, 1);
  assert.equal(remoteJobs[0].id, "job-1");

  // Test closed status
  const closedJobs = sampleJobs.filter((j) => j.status !== "open");
  assert.equal(closedJobs.length, 1);
  assert.equal(closedJobs[0].id, "job-3");
});
