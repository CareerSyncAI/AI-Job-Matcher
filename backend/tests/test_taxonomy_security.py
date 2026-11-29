import time

from app.services.taxonomy import _THIRD_PARTY_RE, taxonomy


def test_codeql_17_adversarial_space_complexity():
    """
    CodeQL Alert #17 Regression Test:
    Ensures that polynomial/exponential regular expression backtracking is eliminated.
    Scanning text with tens of thousands of consecutive whitespace repetitions must terminate
    in less than 100 milliseconds.
    """
    adversarial_clauses = [
        "worked with" + "  " * 20000 + "!",
        "worked alongside" + "  " * 20000 + "team",
        "assisted" + "\t" * 20000 + "engineers",
        "managed" + " " * 30000 + "team who used",
    ]

    for clause in adversarial_clauses:
        start_time = time.perf_counter()
        _THIRD_PARTY_RE.search(clause)
        elapsed = time.perf_counter() - start_time
        assert elapsed < 0.1, f"Regex search on adversarial clause took too long: {elapsed:.4f}s"


def test_third_party_detection_ordinary_variations():
    """
    Verify all intended variations of third-party attribution are accurately recognized.
    """
    examples = [
        ("Built APIs; worked with the team who deployed Kubernetes.", "Kubernetes"),
        ("worked alongside engineers who maintained Docker.", "Docker"),
        ("worked with a team that used Redis.", "Redis"),
        ("assisted the team with PostgreSQL migrations.", "PostgreSQL"),
        ("assisted a developer who configured AWS.", "AWS"),
        ("managed a team that used FastAPI in production.", "FastAPI"),
        ("Engineers at another company wrote Python services.", "Python"),
        ("Software developed by another vendor using React.", "React"),
    ]

    for text, expected_skill in examples:
        evidence = taxonomy.extract_skill_evidence_from_text(text)
        unsupported = {item["canonical_name"]: item for item in evidence["unsupported"]}
        assert expected_skill in unsupported, f"Expected {expected_skill} to be unsupported in: {text}"
        assert unsupported[expected_skill]["unsupported_reason"] == "third_party"


def test_supported_skills_with_punctuation_aliases_and_multiword():
    """
    Verify ordinary, punctuation-bearing, aliased, and multi-word skill extraction
    remains completely supported and unaffected by the security remediation.
    """
    text = (
        "Core competencies: Python, C++, C#, Node.js, and Spring Boot. "
        "Also extensive hands-on experience with FastAPI, PostgreSQL, and Scikit-Learn."
    )
    evidence = taxonomy.extract_skill_evidence_from_text(text)
    supported_names = {item["canonical_name"] for item in evidence["supported"]}

    expected = {
        "Python",
        "C++",
        "C#",
        "Node.js",
        "Spring Boot",
        "FastAPI",
        "PostgreSQL",
        "Scikit-Learn",
    }
    assert expected.issubset(supported_names), f"Missing skills: {expected - supported_names}"
    assert len(evidence["unsupported"]) == 0
