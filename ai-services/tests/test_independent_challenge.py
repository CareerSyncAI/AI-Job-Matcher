"""Protect the separate development and held-out evidence cases from overlap."""

import json

from benchmarks.run_challenge import load_groups, load_independent_groups
from src.api.schemas import CandidateProfilePayload, JobRequisitionPayload


def test_independent_challenge_partitions_keep_profiles_and_jobs_disjoint():
    partitions = [load_groups(expanded=True), load_independent_groups("development"), load_independent_groups("held_out")]
    observed_jobs = set()
    observed_profiles = set()
    observed_ids = set()
    observed_resume_text = set()
    assert [sum(len(group["cases"]) for group in split) for split in partitions] == [41, 15, 21]
    for groups in partitions:
        for group in groups:
            job = JobRequisitionPayload.model_validate(group["job_requisition"])
            job_key = (" ".join(job.title.casefold().split()), " ".join((job.description or "").casefold().split()))
            assert job_key not in observed_jobs
            observed_jobs.add(job_key)
            group_ids = set()
            for case in group["cases"]:
                profile = CandidateProfilePayload.model_validate(case["candidate_profile"])
                profile_key = json.dumps(profile.model_dump(), sort_keys=True).casefold()
                assert profile_key not in observed_profiles
                assert case["id"] not in observed_ids
                observed_profiles.add(profile_key)
                observed_ids.add(case["id"])
                group_ids.add(case["id"])
                if "resume_text" in case:
                    text_key = " ".join(case["resume_text"].casefold().split())
                    assert text_key not in observed_resume_text
                    observed_resume_text.add(text_key)
                    assert case["expected_months"] >= 0
                    assert set(case["expected_skills"]) <= case["expected_evidence"].keys()
            for field in ("semantic_order", "qualification_order"):
                assert all(higher != lower and {higher, lower} <= group_ids and note for higher, lower, note in group[field])
