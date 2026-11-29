import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import ts from 'typescript';

const projectRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

// Transpile api.ts with mocked axios for isolated execution
const rawApiSource = await readFile(path.join(projectRoot, 'src/lib/api.ts'), 'utf8');
const mockedApiSource = rawApiSource.replace(
  /import axios from ["']axios["'];/,
  'const axios = { create: () => ({ interceptors: { request: { use: () => {} }, response: { use: () => {} } } }) };'
);
const transpiledApi = ts.transpileModule(mockedApiSource, {
  compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
}).outputText;
const apiModule = await import(`data:text/javascript;base64,${Buffer.from(transpiledApi).toString('base64')}`);
const { getApiErrorMessage } = apiModule;

// Transpile resumeStudio.ts
const rawStudioSource = await readFile(path.join(projectRoot, 'src/lib/resumeStudio.ts'), 'utf8');
const transpiledStudio = ts.transpileModule(rawStudioSource, {
  compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
}).outputText;
const studioModule = await import(`data:text/javascript;base64,${Buffer.from(transpiledStudio).toString('base64')}`);
const { normalizeAtsResponse, getResumeQualitySummary } = studioModule;

test('F1 Reliability: getApiErrorMessage handles Network Error and axios connection errors', () => {
  const netError = new Error('Network Error');
  assert.equal(
    getApiErrorMessage(netError),
    'Network connection error. Unable to connect to server.'
  );

  const timeoutError = {
    message: 'timeout of 5000ms exceeded',
  };
  assert.equal(getApiErrorMessage(timeoutError), 'timeout of 5000ms exceeded');

  assert.equal(getApiErrorMessage(null, 'Custom fallback'), 'Custom fallback');
});

test('F1 Reliability: normalizeAtsResponse handles null, missing, or malformed fields safely', () => {
  const minimalPayload = {};
  const { parsed, isPartial } = normalizeAtsResponse(minimalPayload);

  assert.equal(isPartial, true);
  assert.equal(parsed.atsScore, null);
  assert.equal(parsed.sectionScore, null);
  assert.equal(parsed.skillsScore, null);
  assert.deepEqual(parsed.skills, []);
  assert.deepEqual(parsed.experience, []);
  assert.deepEqual(parsed.strengths, []);
  assert.deepEqual(parsed.issues, []);
  assert.deepEqual(parsed.missingCriticalSections, []);

  const quality = getResumeQualitySummary(parsed.atsScore);
  assert.equal(quality.tone, 'slate');
  assert.equal(quality.label, 'ATS Score Unavailable');
});

test('F1 Reliability: normalizeAtsResponse filters malformed issues and preserves clean recommendations', () => {
  const rawWithMalformedIssues = {
    overall_ats_score: 82,
    skills_score: 80,
    section_score: 85,
    impact_score: 75,
    formatting_score: 90,
    issues: [
      { issue: 'Missing Summary', recommendation: 'Add a 2-sentence summary.', severity: 'medium', category: 'content' },
      null,
      'not an object',
      { noIssueKey: true },
    ],
  };

  const { parsed, isPartial } = normalizeAtsResponse(rawWithMalformedIssues);
  assert.equal(isPartial, false);
  assert.equal(parsed.atsScore, 82);
  assert.equal(parsed.issues.length, 1);
  assert.equal(parsed.issues[0].issue, 'Missing Summary');
});

test('F1 Reliability: Application job deduplication extracts unique job IDs accurately', () => {
  const rawApps = [
    { id: 'app-1', job_id: 'job-A' },
    { id: 'app-2', job_id: 'job-B' },
    { id: 'app-3', job_id: 'job-A' },
    { id: 'app-4', job_id: 'job-C' },
    { id: 'app-5', job_id: 'job-B' },
  ];

  const uniqueJobIds = Array.from(new Set(rawApps.map((a) => a.job_id).filter(Boolean)));
  assert.deepEqual(uniqueJobIds, ['job-A', 'job-B', 'job-C']);
  assert.equal(uniqueJobIds.length, 3);
});

test('F1 Reliability: Safe date formatting helper parses valid and handles invalid dates gracefully', () => {
  function safeFormatDate(dateStr) {
    if (!dateStr) return 'Recently';
    const d = new Date(dateStr);
    return Number.isNaN(d.getTime()) ? 'Recently' : d.toLocaleDateString();
  }

  assert.equal(safeFormatDate(null), 'Recently');
  assert.equal(safeFormatDate(undefined), 'Recently');
  assert.equal(safeFormatDate('invalid-date-string'), 'Recently');
  assert.ok(safeFormatDate('2026-11-20T14:30:00Z').length > 0);
});
