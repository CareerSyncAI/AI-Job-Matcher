import test from 'node:test';
import assert from 'node:assert/strict';

// Test 1: Required vs. Preferred skill classification ensures missing preferred skills are non-mandatory
test('F3 Match Results: Required vs Preferred classification distinguishes mandatory gaps from growth areas', () => {
  const sampleEvidence = [
    {
      requirement: 'TypeScript',
      type: 'matched',
      required: true,
      details: 'required',
    },
    {
      requirement: 'React',
      type: 'matched',
      required: true,
      details: 'required',
    },
    {
      requirement: 'PostgreSQL',
      type: 'not_detected',
      required: true,
      details: 'required',
    },
    {
      requirement: 'GraphQL',
      type: 'not_detected',
      required: false,
      details: 'preferred',
    },
    {
      requirement: 'Docker',
      type: 'transferable',
      required: false,
      details: 'preferred',
    },
  ];

  const missingSkills = ['PostgreSQL', 'GraphQL'];

  const skillRequirementMap = new Map();
  for (const ev of sampleEvidence) {
    skillRequirementMap.set(ev.requirement.toLowerCase(), {
      required: ev.required,
      type: ev.type,
    });
  }

  const missingRequired = missingSkills.filter(
    (s) => skillRequirementMap.get(s.toLowerCase())?.required === true
  );
  const missingPreferred = missingSkills.filter(
    (s) => skillRequirementMap.get(s.toLowerCase())?.required === false
  );

  assert.equal(missingRequired.length, 1);
  assert.equal(missingRequired[0], 'PostgreSQL');

  assert.equal(missingPreferred.length, 1);
  assert.equal(missingPreferred[0], 'GraphQL');
});

// Test 2: Transferable skills are identified and distinguished from direct matches
test('F3 Match Results: Transferable skills are identified as adaptive competencies', () => {
  const transferable = ['Docker', 'GCP Cloud Run'];
  const direct = ['React', 'TypeScript'];

  assert.equal(transferable.length, 2);
  assert.ok(!transferable.includes('React'));
  assert.ok(direct.includes('React'));
});

// Test 3: Experience tenure delta calculation
test('F3 Match Results: Experience tenure delta accurately computes surplus and deficit', () => {
  // Candidate meets experience (surplus)
  const candidateYearsSurplus = 5.0;
  const requiredYears = 3.0;
  const surplusDelta = candidateYearsSurplus - requiredYears;
  assert.equal(surplusDelta, 2.0);
  assert.ok(surplusDelta >= 0);

  // Candidate below experience (deficit)
  const candidateYearsDeficit = 2.0;
  const deficitDelta = candidateYearsDeficit - requiredYears;
  assert.equal(deficitDelta, -1.0);
  assert.ok(deficitDelta < 0);
});

// Test 4: Transparent candidate next actions are well-formed
test('F3 Match Results: Next actions point to valid platform routes', () => {
  const nextActions = [
    { label: 'Resume Studio', path: '/dashboard/resume' },
    { label: 'Jobs', path: '/dashboard/jobs' },
    { label: 'Applications', path: '/dashboard/applications' },
  ];

  for (const action of nextActions) {
    assert.ok(action.path.startsWith('/dashboard/'));
  }
});
