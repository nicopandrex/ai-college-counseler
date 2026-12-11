"""The "My audit" page data: read from the audit and derive_state only."""

from planner_ingest.chat_setup import sample_audit
from planner_ingest.record import _grade, _plain, audit_record
from planner_ingest.state import derive_state


def test_requirements_are_grouped_by_program_with_their_status() -> None:
    audit = sample_audit()
    record = audit_record(audit, derive_state(audit))
    blocks = {b["title"]: b for b in record["blocks"]}
    assert set(blocks) == {"Bachelor of Science", "Computer Science", "General Education"}
    rows = {r["title"]: r for r in blocks["Computer Science"]["requirements"]}
    assert rows["Computer Programming I"]["status"] == "done"
    assert rows["Computer Programming I"]["courses"] == ["CS 1210"]
    assert rows["Intermediate Programming"]["status"] == "in_progress"  # CS 2100 in progress
    assert rows["Data Structures & Algorithms"]["status"] == "open"
    assert rows["Data Structures & Algorithms"]["still_needed"] == "1 Class in CS 2240"
    assert blocks["Computer Science"]["status"] == "open"


def test_courses_are_listed_by_term_in_order() -> None:
    audit = sample_audit()
    record = audit_record(audit, derive_state(audit))
    assert [t["term"] for t in record["terms"]] == ["Fall 2025", "Spring 2026", "Fall 2026"]
    fall = {c["code"]: c for c in record["terms"][2]["courses"]}
    assert fall["CS 2100"]["status"] == "in_progress" and fall["CS 2100"]["grade"] is None
    assert record["programs"][1] == {"type": "major", "name": "Computer Science"}


def test_audit_wording_is_tidied_not_changed() -> None:
    assert _grade("B logic=") == "B" and _grade(None) is None
    plain = _plain("Still needed: 1 Class in @ @ with attribute = AH1")
    assert plain == "1 Class in any AH1 course"
