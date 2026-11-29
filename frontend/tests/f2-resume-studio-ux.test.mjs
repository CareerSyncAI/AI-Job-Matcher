import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import ts from 'typescript';

const projectRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

const rawLibSource = await readFile(path.join(projectRoot, 'src/lib/resumeStudio.ts'), 'utf8');
const transpiledLib = ts.transpileModule(rawLibSource, {
  compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
}).outputText;
const libDataUrl = `data:text/javascript;base64,${Buffer.from(transpiledLib).toString('base64')}`;
const resumeStudio = await import(libDataUrl);

const {
  ATS_DIMENSION_EXPLANATIONS,
  prioritizeResumeIssues,
  getSectionGuidance,
  getResumeQualitySummary,
} = resumeStudio;

test('F2 UX: ATS dimension explanations cover all 4 core dimensions with actionable tips', () => {
  const expectedKeys = ['skillsScore', 'formattingScore', 'impactScore', 'sectionScore'];
  for (const key of expectedKeys) {
    const dim = ATS_DIMENSION_EXPLANATIONS[key];
    assert.ok(dim, `Missing dimension explanation for ${key}`);
    assert.ok(dim.title.length > 0, `Title must not be empty for ${key}`);
    assert.ok(dim.description.length > 20, `Description must be explanatory for ${key}`);
    assert.ok(dim.tip.length > 10, `Action tip must be provided for ${key}`);
  }
});

test('F2 UX: prioritizeResumeIssues ranks critical and missing section issues as High priority', () => {
  const sampleIssues = [
    {
      category: 'missing_section',
      severity: 'critical',
      issue: 'Education section not found',
      recommendation: 'Add Education section with degree and year',
    },
    {
      category: 'impact',
      severity: 'warning',
      issue: 'Few quantifiable metrics found',
      recommendation: 'Add % improvements or team scale',
    },
    {
      category: 'formatting',
      severity: 'info',
      issue: 'Consider consistent date formatting',
      recommendation: 'Use MM/YYYY or Month YYYY consistently',
    },
  ];

  const prioritized = prioritizeResumeIssues(sampleIssues);
  assert.equal(prioritized.high.length, 1);
  assert.equal(prioritized.high[0].issue, 'Education section not found');

  assert.equal(prioritized.medium.length, 1);
  assert.equal(prioritized.medium[0].issue, 'Few quantifiable metrics found');

  assert.equal(prioritized.low.length, 1);
  assert.equal(prioritized.low[0].issue, 'Consider consistent date formatting');
});

test('F2 UX: prioritizeResumeIssues handles null, empty, and malformed issue lists safely', () => {
  assert.deepEqual(prioritizeResumeIssues(null), { high: [], medium: [], low: [] });
  assert.deepEqual(prioritizeResumeIssues(undefined), { high: [], medium: [], low: [] });
  assert.deepEqual(prioritizeResumeIssues([]), { high: [], medium: [], low: [] });
  
  const malformed = [null, undefined, { issue: 123 }, { issue: 'Valid issue', severity: 'critical' }];
  const res = prioritizeResumeIssues(malformed);
  assert.equal(res.high.length, 1);
  assert.equal(res.high[0].issue, 'Valid issue');
});

test('F2 UX: getSectionGuidance returns structured guidance for all standard resume sections', () => {
  const sections = ['experience', 'education', 'skills', 'contact', 'summary'];
  for (const sec of sections) {
    const result = getSectionGuidance(sec);
    assert.ok(result.label.length > 0);
    assert.ok(result.guidance.length > 15);
  }

  // Fallback for custom or novel sections
  const custom = getSectionGuidance('certifications');
  assert.equal(custom.label, 'Certifications');
  assert.ok(custom.guidance.includes('certifications'));
});

test('F2 UX: Resume quality summary provides consistent tone mapping', () => {
  assert.equal(getResumeQualitySummary(90).tone, 'emerald');
  assert.equal(getResumeQualitySummary(75).tone, 'amber');
  assert.equal(getResumeQualitySummary(50).tone, 'rose');
  assert.equal(getResumeQualitySummary(null).tone, 'slate');
});
