"""Project provenance through the extraction API."""

import pytest


@pytest.mark.parametrize("text", [
    "Capstone Coordinator at University | Jan 2020 - Dec 2023",
    "Clinical Rotations\nWard Trainee at University | Jan 2020 - Dec 2023",
])
def test_project_dates_are_not_promoted_when_work_section_is_absent(client, text):
    result = client.post("/api/v1/ai/extract-entities", json={
        "text": text,
        "sections": {"projects": "Ward Trainee at University | Jan 2020 - Dec 2023\nUsed EHR for ward notes."},
    })
    assert result.status_code == 200
    entities = result.json()["entities"]
    assert entities["total_experience_months"] == 0
    assert entities["experience"] == []
    assert any(skill["source_section"] == "projects" for skill in entities["skills"])
