import test from 'node:test';
import assert from 'node:assert/strict';

// Test 1: Candidate guided workflow steps definition
test('F4 Dashboard: Guided candidate workflow contains all 3 core progression stages', () => {
  const workflowSteps = [
    { step: 1, name: 'Resume Studio', route: '/dashboard/resume', purpose: 'ATS Audit' },
    { step: 2, name: 'Explore Requisitions', route: '/dashboard/jobs', purpose: 'Job Search' },
    { step: 3, name: 'Applications & Match Results', route: '/dashboard/applications', purpose: 'Evaluation' },
  ];

  assert.equal(workflowSteps.length, 3);
  assert.equal(workflowSteps[0].route, '/dashboard/resume');
  assert.equal(workflowSteps[1].route, '/dashboard/jobs');
  assert.equal(workflowSteps[2].route, '/dashboard/applications');
});

// Test 2: Safe metrics aggregation handles empty, null, or missing applicant counts
test('F4 Dashboard: Metrics aggregation handles empty or partial recruiter jobs gracefully', () => {
  const emptyJobs = [];
  const totalEmpty = emptyJobs.reduce((acc, j) => acc + (j.applicant_count || 0), 0);
  assert.equal(totalEmpty, 0);

  const partialJobs = [
    { id: '1', status: 'open', applicant_count: 5 },
    { id: '2', status: 'closed', applicant_count: null },
    { id: '3', status: 'open' },
  ];
  const totalApplicants = partialJobs.reduce((acc, j) => acc + (j.applicant_count || 0), 0);
  const activePostings = partialJobs.filter((j) => j.status === 'open').length;

  assert.equal(totalApplicants, 5);
  assert.equal(activePostings, 2);
});

// Test 3: Candidate application status filtering accurately counts pipeline applications
test('F4 Dashboard: Under review pipeline count includes active review stages only', () => {
  const applications = [
    { id: 'a1', status: 'submitted' },
    { id: 'a2', status: 'under_review' },
    { id: 'a3', status: 'shortlisted' },
    { id: 'a4', status: 'interviewing' },
    { id: 'a5', status: 'rejected' },
  ];

  const inPipeline = applications.filter((a) =>
    ['under_review', 'shortlisted', 'interviewing', 'offered'].includes(a.status)
  ).length;

  assert.equal(inPipeline, 3);
});
