import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";
import ts from "typescript";

const projectRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

// Transpile and load qualificationPresentation.ts
const rawSource = await readFile(
  path.join(projectRoot, "src/lib/qualificationPresentation.ts"),
  "utf8"
);
const transpiled = ts.transpileModule(rawSource, {
  compilerOptions: {
    module: ts.ModuleKind.ESNext,
    target: ts.ScriptTarget.ES2022,
  },
}).outputText;

const qualModule = await import(
  `data:text/javascript;base64,${Buffer.from(transpiled).toString("base64")}`
);
const { evaluateQualificationCoverage } = qualModule;

test("F16.1 & F16.2: evaluateQualificationCoverage confirms 'All met' ONLY when all required skills are directly satisfied", () => {
  const sampleData = {
    matched_skills: ["Python", "PostgreSQL"],
    missing_skills: [],
    transferable_skills: [],
    skill_evidence: [
      {
        requirement: "Python",
        claim: "Python backend expertise",
        type: "matched",
        required: true,
      },
      {
        requirement: "PostgreSQL",
        claim: "Database indexing and queries",
        type: "matched",
        required: true,
      },
    ],
  };

  const res = evaluateQualificationCoverage(sampleData);
  assert.equal(res.isAllMet, true, "isAllMet must be true for direct mandatory matches");
  assert.equal(res.hasMandatoryGaps, false);
  assert.equal(res.hasTransferableOnly, false);
  assert.equal(res.hasIncompleteEvidence, false);
  assert.equal(res.metricGapsCount, 0);
  assert.equal(res.metricGapsLabel, "All met");
  assert.equal(res.metricColorClass, "text-emerald-500");
});

test("F16.1 & F16.2: evaluateQualificationCoverage prevents 'All met' when mandatory skill relies on transferable evidence", () => {
  // Scenario: Candidate satisfies Python directly, but FastAPI (mandatory) is satisfied through transferable evidence (Django)
  // missing_skills is empty in data, but requirement has type 'transferable'
  const sampleData = {
    matched_skills: ["Python"],
    missing_skills: [],
    transferable_skills: ["FastAPI"],
    skill_evidence: [
      {
        requirement: "Python",
        claim: "Python backend experience",
        type: "matched",
        required: true,
      },
      {
        requirement: "FastAPI",
        claim: "Transferable capability via Django",
        type: "transferable",
        required: true,
      },
    ],
  };

  const res = evaluateQualificationCoverage(sampleData);
  assert.equal(res.isAllMet, false, "Must NEVER be All met when mandatory skill has only transferable evidence");
  assert.equal(res.hasTransferableOnly, true, "hasTransferableOnly must be true");
  assert.equal(res.hasMandatoryGaps, false, "Not a hard gap because candidate has transferable evidence");
  assert.equal(res.metricGapsCount, 1);
  assert.equal(res.metricGapsLabel, "transferable");
  assert.equal(res.metricColorClass, "text-teal-400");
  assert.deepEqual(res.requiredSkillsTransferable, ["FastAPI"]);
});

test("F16.1 & F16.2: evaluateQualificationCoverage detects mandatory gaps and reports truthful count and rose token", () => {
  const sampleData = {
    matched_skills: ["Python"],
    missing_skills: ["Kubernetes", "AWS"],
    transferable_skills: [],
    skill_evidence: [
      {
        requirement: "Python",
        claim: "Python experience",
        type: "matched",
        required: true,
      },
      {
        requirement: "Kubernetes",
        claim: "Missing Kubernetes",
        type: "not_detected",
        required: true,
      },
      {
        requirement: "AWS",
        claim: "Missing AWS",
        type: "gap",
        required: true,
      },
    ],
  };

  const res = evaluateQualificationCoverage(sampleData);
  assert.equal(res.isAllMet, false);
  assert.equal(res.hasMandatoryGaps, true);
  assert.equal(res.metricGapsCount, 2);
  assert.equal(res.metricGapsLabel, "mandatory gaps");
  assert.equal(res.metricColorClass, "text-rose-400");
  assert.equal(res.requiredSkillsMissing.length, 2);
});

test("F16.1 & F16.2: evaluateQualificationCoverage distinguishes preferred-only gaps without failing mandatory coverage", () => {
  const sampleData = {
    matched_skills: ["Python", "FastAPI"],
    missing_skills: ["Docker"],
    transferable_skills: [],
    skill_evidence: [
      {
        requirement: "Python",
        claim: "Python experience",
        type: "matched",
        required: true,
      },
      {
        requirement: "FastAPI",
        claim: "FastAPI experience",
        type: "matched",
        required: true,
      },
      {
        requirement: "Docker",
        claim: "Docker experience missing",
        type: "not_detected",
        required: false, // Preferred skill
      },
    ],
  };

  const res = evaluateQualificationCoverage(sampleData);
  assert.equal(res.isAllMet, true, "Mandatory requirements are all met");
  assert.equal(res.hasMandatoryGaps, false);
  assert.equal(res.metricGapsCount, 0);
  assert.equal(res.metricGapsLabel, "All met");
  assert.equal(res.preferredSkillsMissing.length, 1);
  assert.deepEqual(res.preferredSkillsMissing, ["Docker"]);
});

test("F16.1 & F16.2: evaluateQualificationCoverage flags unverified requirement metadata truthfully", () => {
  const sampleData = {
    matched_skills: ["Python"],
    missing_skills: [],
    transferable_skills: [],
    skill_evidence: [
      {
        requirement: "Python",
        claim: "Python experience",
        type: "incomplete",
        required: true,
      },
    ],
  };

  const res = evaluateQualificationCoverage(sampleData);
  assert.equal(res.isAllMet, false);
  assert.equal(res.hasIncompleteEvidence, true);
  assert.equal(res.metricGapsLabel, "unverified");
  assert.equal(res.metricColorClass, "text-amber-400");
});

test("F16.1 & F16.2: evaluateQualificationCoverage handles requisitions with no requirements specified", () => {
  const emptyData = {
    matched_skills: [],
    missing_skills: [],
    transferable_skills: [],
    skill_evidence: [],
  };

  const res = evaluateQualificationCoverage(emptyData);
  assert.equal(res.isAllMet, false);
  assert.equal(res.hasNoRequirementsSpecified, true);
  assert.equal(res.metricGapsCount, 0);
  assert.equal(res.metricGapsLabel, "none specified");
});

test("F16.3 & F16.4: activeResume.ts supports account-scoped storage keys and clearing on logout", () => {
  const helperPath = path.join(projectRoot, "src/lib/activeResume.ts");
  assert.ok(existsSync(helperPath), "activeResume.ts exists");
  const content = readFileSync(helperPath, "utf8");

  assert.ok(content.includes("export function clearActiveResumeOnLogout"), "Exports clearActiveResumeOnLogout");
  assert.ok(content.includes("getActiveResumeStorageKey"), "Includes account-scoped storage key generator");

  const authPath = path.join(projectRoot, "src/lib/auth.tsx");
  assert.ok(existsSync(authPath), "auth.tsx exists");
  const authContent = readFileSync(authPath, "utf8");
  assert.ok(authContent.includes("clearActiveResumeOnLogout()"), "auth.tsx calls clearActiveResumeOnLogout on logout");
});

test("F16.5: jobs/page.tsx guards against recommendation race conditions and offers resume switch", () => {
  const jobsPath = path.join(projectRoot, "src/app/dashboard/jobs/page.tsx");
  assert.ok(existsSync(jobsPath), "jobs/page.tsx exists");
  const content = readFileSync(jobsPath, "utf8");

  assert.ok(content.includes("lastRequestedResumeIdRef"), "Uses lastRequestedResumeIdRef to track inflight requests");
  assert.ok(content.includes("lastRequestedResumeIdRef.current !== reqResumeId"), "Guards response handling against race conditions");
  assert.ok(content.includes("otherCompleted"), "Checks for alternative completed resumes in empty state");
  assert.ok(content.includes("Switch to completed resume"), "Provides 1-click button to switch to completed resume");
});

test("F16.6: match-results/page.tsx integrates evaluateQualificationCoverage", () => {
  const matchPath = path.join(
    projectRoot,
    "src/app/dashboard/applications/[id]/match-results/page.tsx"
  );
  assert.ok(existsSync(matchPath), "match-results/page.tsx exists");
  const content = readFileSync(matchPath, "utf8");

  assert.ok(
    content.includes("evaluateQualificationCoverage"),
    "Imports and uses evaluateQualificationCoverage in match-results/page.tsx"
  );
  assert.ok(
    content.includes("qualificationCoverage.metricColorClass"),
    "Renders Metric 4 with qualificationCoverage.metricColorClass"
  );
  assert.ok(
    content.includes("qualificationCoverage.metricGapsLabel"),
    "Renders Metric 4 with qualificationCoverage.metricGapsLabel"
  );
});
