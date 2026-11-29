import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const pipelinePath = path.join(__dirname, "../src/components/AnalysisPipeline.tsx");
const matchResultsPath = path.join(
  __dirname,
  "../src/app/dashboard/applications/[id]/match-results/page.tsx"
);
const resumeResultsPath = path.join(__dirname, "../src/components/ResumeStudioResults.tsx");

test("Phase F8: AnalysisPipeline distinguishes stage completion from execution time percentage", () => {
  assert.ok(fs.existsSync(pipelinePath), "AnalysisPipeline exists");
  const content = fs.readFileSync(pipelinePath, "utf-8");

  // Verify stage progress presentation
  assert.ok(content.includes("Stage"), "Displays stage progress label");
  assert.ok(
    content.includes("Progress indicates stage completion order, not elapsed execution time"),
    "Explains that progress denotes sequential stage completion rather than execution time"
  );

  // Verify no fake remaining execution time countdown
  assert.ok(!content.includes("seconds remaining"), "Does not fabricate remaining time countdown");
  assert.ok(!content.includes("estimated time:"), "Does not invent arbitrary estimation");
});

test("Phase F8: Match Results presentation ensures explanation integrity and no fake hiring probabilities", () => {
  assert.ok(fs.existsSync(matchResultsPath), "Match Results page exists");
  const content = fs.readFileSync(matchResultsPath, "utf-8");

  // Verify truthful algorithmic compatibility phrasing
  assert.ok(
    content.includes("not a guaranteed hiring probability"),
    "Explicitly clarifies that match results are not guaranteed hiring probabilities"
  );
  assert.ok(
    content.includes("weighted evaluation of skills coverage"),
    "Accurately describes multi-factor weighted evaluation"
  );

  // Verify grounded evidence rendering
  assert.ok(content.includes("source_section"), "Renders source section metadata");
  assert.ok(content.includes("character_start"), "Renders character spans where provided");
  assert.ok(content.includes("Verbatim Source Excerpt:"), "Identifies verbatim evidence excerpts");
});

test("Phase F8: ResumeStudioResults distinguishes information gaps from poor quality", () => {
  assert.ok(fs.existsSync(resumeResultsPath), "ResumeStudioResults exists");
  const content = fs.readFileSync(resumeResultsPath, "utf-8");

  // Verify Quality vs Job Suitability notice
  assert.ok(content.includes("Quality vs. Job Suitability"), "Explains quality vs job suitability");
  assert.ok(content.includes("Information Gaps vs. Quality Issues"), "Explains information gaps vs quality issues");
  assert.ok(content.includes("Extracted Canonical Skills"), "Labels skills as grounded canonical extractions");
});
