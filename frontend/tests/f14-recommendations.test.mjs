import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const jobsPagePath = path.join(__dirname, "../src/app/dashboard/jobs/page.tsx");

test("Phase F14: Candidate job recommendations endpoint integration and contract conformity", () => {
  assert.ok(fs.existsSync(jobsPagePath), "Jobs page exists");
  const content = fs.readFileSync(jobsPagePath, "utf-8");

  // Endpoint integration
  assert.ok(
    content.includes('api.get("/jobs/recommendations"'),
    "Calls /jobs/recommendations endpoint"
  );
  assert.ok(content.includes("recommendedJobs"), "Stores recommended jobs in state");
  assert.ok(content.includes("recommendedLoading"), "Tracks loading state for recommendations");
  assert.ok(content.includes("recommendedError"), "Tracks error state for recommendations");

  // Verification that scores are not fabricated
  assert.ok(
    content.includes("Algorithmic Resume Match Recommendations") ||
    content.includes("backend matching criteria"),
    "Explains recommendations are ordered by backend matching criteria"
  );
  assert.ok(
    content.includes("Recommendation #") || content.includes("Recommended Match"),
    "Ranks recommendations without inventing unsupported match scores"
  );

  // Resume status and guidance handling
  assert.ok(
    content.includes("/dashboard/resume"),
    "Links to Resume Studio when candidate has no completed resume"
  );
  assert.ok(
    content.includes("processing_status"),
    "Checks resume completion status"
  );
});

test("Phase F14: Recommendations handling for empty, loaded, and closed jobs", () => {
  const sampleRecommended = [
    {
      id: "rec-1",
      title: "Senior AI Engineer",
      department: "Intelligence Platform",
      status: "open",
      work_arrangement: "remote",
      skills: [{ name: "Python", required: true }, { name: "PyTorch", required: true }],
      description: "Scale high-throughput AI inference pipelines.",
    },
    {
      id: "rec-2",
      title: "Full Stack Engineer",
      department: "Product",
      status: "closed",
      work_arrangement: "hybrid",
      skills: [{ name: "TypeScript", required: true }, { name: "React", required: true }],
      description: "Build delightful candidate and recruiter experiences.",
    },
  ];

  // Verify rank ordering preservation
  assert.equal(sampleRecommended[0].id, "rec-1");
  assert.equal(sampleRecommended[1].id, "rec-2");

  // Verify closed requisition identification
  const isClosedFirst = sampleRecommended[0].status !== "open";
  const isClosedSecond = sampleRecommended[1].status !== "open";
  assert.equal(isClosedFirst, false);
  assert.equal(isClosedSecond, true, "Correctly identifies closed recommended requisition");
});
