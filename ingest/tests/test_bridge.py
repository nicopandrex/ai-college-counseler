import json
from pathlib import Path

from synth_degreeworks import sample_audit

from planner_ingest.bridge import parse_still_needed, student_term
from planner_ingest.config import load_school_config
from planner_ingest.extraction import ExtractedAudit
from planner_ingest.layout import parse_layout
from planner_ingest.state import derive_state
from planner_ingest.validate import finalize

FIXTURE = Path(__file__).parent / "fixtures" / "synthetic_extraction.json"


def test_still_needed_course_lists_carry_the_subject_forward() -> None:
    selectors, excluded = parse_still_needed(
        "Still needed: 3 Credits in CHIN 1070 or 1012 or HST 1440 or PHIL 1750"
    )
    assert selectors == ["CHIN 1070", "CHIN 1012", "HST 1440", "PHIL 1750"]
    assert excluded == []


def test_still_needed_ranges_and_wildcards() -> None:
    selectors, _ = parse_still_needed("Still needed: 6 Credits in CS 3000:3990 or 3993 or 5@ or 6@")
    assert selectors == ["CS 3000:3990", "CS 3993", "CS 5@", "CS 6@"]


def test_still_needed_attribute_with_exception() -> None:
    text = (
        "Still needed: 2 Classes in @ @ with attribute = AH3 Except @ @ with discipline = CAS "
        "and course number = 1720"
    )
    selectors, excluded = parse_still_needed(text)
    assert selectors == ["@ @ with attribute = AH3"]
    assert excluded == ["CAS 1720"]


def test_still_needed_without_a_course_list() -> None:
    assert parse_still_needed("Still needed: See Catamount Core section") == ([], [])
    assert parse_still_needed(None) == ([], [])


def test_student_term_targets_only_open_plannable_requirements(tmp_path: Path) -> None:
    layout = parse_layout(sample_audit(tmp_path / "a.pdf"), load_school_config("uvm"))
    raw = ExtractedAudit.model_validate(json.loads(FIXTURE.read_text()))
    audit, _ = finalize(raw, layout, load_school_config("uvm"))  # dotted, structure-derived ids
    term = student_term(audit, derive_state(audit))
    assert set(term.open_requirements) == {
        "bachelor_science_test.senior_seminar",  # still needed: 1 Class in CS 3920
        "bachelor_science_test.choose_one_track.track_1.calculus_ii",  # rule: MATH 1248
    }  # groups (CHOOSE ONE TRACK, TRACK 1) are covered through their children
    assert term.open_requirements["bachelor_science_test.senior_seminar"].selectors == ("CS 3920",)
    assert "CS 2500" in term.unplannable_courses  # in progress
    assert "CS 2500" in term.counted_courses


def test_still_needed_prefix_is_optional() -> None:
    text = (
        "2 Classes in @ @ with attribute = AH3 "
        "Except @ @ with discipline = CAS and course number = 1720"
    )
    assert parse_still_needed(text) == (["@ @ with attribute = AH3"], ["CAS 1720"])
    assert parse_still_needed("You must complete 2 courses in the major") == ([], [])


def test_standing_comes_from_the_audits_own_words() -> None:
    from planner_ingest.bridge import standing_from

    assert standing_from("03 - Junior") == "junior"
    assert standing_from("Senior") == "senior"
    assert standing_from("Graduate") == "graduate"
    assert standing_from(None) is None
    assert standing_from("Level 3") is None  # unknown wording: not guessed


def test_needed_amount_and_unit_come_from_the_still_needed_line() -> None:
    from planner_ingest.bridge import needed_amount

    assert needed_amount("Still needed: 6 Credits in CS 3000:3990 or 3993") == (6.0, "credits")
    assert needed_amount("2 Classes in @ @ with attribute = AH3") == (2.0, "courses")
    assert needed_amount("Still needed: 1 Class in CS 3920") == (1.0, "courses")
    assert needed_amount("Still needed: See Catamount Core section") == (None, None)


def test_targets_carry_readable_titles_and_amounts(tmp_path: Path) -> None:
    layout = parse_layout(sample_audit(tmp_path / "a.pdf"), load_school_config("uvm"))
    raw = ExtractedAudit.model_validate(json.loads(FIXTURE.read_text()))
    audit, _ = finalize(raw, layout, load_school_config("uvm"))
    target = student_term(audit, derive_state(audit)).open_requirements[
        "bachelor_science_test.choose_one_track.track_1.calculus_ii"
    ]
    assert target.title == "CHOOSE ONE TRACK › TRACK 1 › Calculus II"
    assert (target.needed, target.unit) == (4.0, "credits")  # from the rule: 4 credits of MATH 1248


def test_advisor_approved_courses_make_a_self_designed_concentration_plannable() -> None:
    from planner_ingest.chat_setup import sample_audit as made_up_student
    from planner_ingest.extraction import AuditException, Requirement, UnparsedRule

    req_id = "self_design.focus_track"
    remaining = "See your advisor to design a Focus Track. You still need 12 more credits."
    track = Requirement(
        req_id=req_id,
        title="Self-Designed Concentration requirements",
        program=None,
        status="incomplete",
        rule=UnparsedRule(kind="unparsed", text=remaining),
        still_needed_text=remaining,
        satisfied_by=[],
        has_wildcard=False,
        confidence=0.5,
        source_quote="Self-Designed Concentration requirements",
    )
    approved = [
        AuditException(text=f"Apply {code} here.", applies_to_req_id=req_id, source_quote="x")
        for code in ("NR 4500", "BIOL 3130", "NR 4500")  # a repeat is listed once
    ]
    base = made_up_student()
    audit = base.model_copy(
        update={
            "requirements": [*base.requirements, track],
            "exceptions": [*base.exceptions, *approved],
        }
    )
    target = student_term(audit, derive_state(audit)).open_requirements[req_id]
    assert target.selectors == ("NR 4500", "BIOL 3130")
    assert (target.needed, target.unit) == (12.0, "credits")


def _with(*extra):  # the made-up sample student plus some requirements
    from planner_ingest.chat_setup import sample_audit as made_up_student

    base = made_up_student()
    return base.model_copy(update={"requirements": [*base.requirements, *extra]})


def _req(req_id, title, rule, still=None):
    from planner_ingest.extraction import Requirement

    return Requirement(
        req_id=req_id,
        title=title,
        program=None,
        status="incomplete",
        rule=rule,
        still_needed_text=still,
        satisfied_by=[],
        has_wildcard=False,
        confidence=0.8,
        source_quote=title,
    )


def test_still_needed_lists_of_several_gen_ed_attributes() -> None:
    for text in (
        "Still needed: 3 Credits in @ @ with attribute = D1 or D2",
        "Still needed: 3 Credits in @ @ with attribute = D1 or @ @ with attribute = D2",
    ):
        selectors, _ = parse_still_needed(text)
        assert selectors == ["@ @ with attribute = D1", "@ @ with attribute = D2"]


def test_a_gen_ed_written_as_credits_is_planned() -> None:
    from planner_ingest.extraction import CreditTotalRule

    rule = CreditTotalRule(
        kind="credit_total",
        count=6,
        constraints_text="3 credits in D1 and an additional 3 credits either in D1 or D2",
    )
    still = "You currently have 3; you still need 3 more credits."
    audit = _with(_req("core.diversity", "Complete 6 credits in diversity courses", rule, still))
    target = student_term(audit, derive_state(audit)).open_requirements["core.diversity"]
    assert target.selectors == ("@ @ with attribute = D1", "@ @ with attribute = D2")
    assert (target.needed, target.unit) == (3.0, "credits")


def test_open_requirements_that_cant_be_planned_are_listed_not_dropped() -> None:
    from planner_ingest.bridge import unplanned
    from planner_ingest.extraction import CreditTotalRule, GpaRule, UnparsedRule

    audit = _with(
        _req(
            "minor.total",
            "Total Minor Credit Hour Requirement",
            CreditTotalRule(kind="credit_total", count=15, constraints_text=None),
            "A minimum of 15 credits is required. You need 9 more credits.",
        ),
        _req("minor.gpa", "Minor GPA", GpaRule(kind="gpa", min=2.0, scope_text=None)),
        _req(
            "bs.minor",
            "Minor Requirements",
            UnparsedRule(kind="unparsed", text="Minor Requirements"),
            "See Wildlife Biology Minor section",
        ),
        _req("odd", "Something unusual", UnparsedRule(kind="unparsed", text="Ask your dean")),
    )
    state = derive_state(audit)
    rows = unplanned(audit, state, student_term(audit, state), skip="bs_total")
    assert rows == [
        ("Total Minor Credit Hour Requirement", "9 more credits"),
        ("Something unusual", "see your audit"),
    ]  # the GPA floor and the "See ... section" pointer aren't requirements to plan


def test_a_blocks_own_credit_total_is_not_listed_when_its_requirements_are_planned() -> None:
    from planner_ingest.bridge import unplanned
    from planner_ingest.extraction import CourseListRule, CreditTotalRule

    audit = _with(
        _req(
            "conc.total",
            "Total Concentration Credits",
            CreditTotalRule(kind="credit_total", count=12, constraints_text=None),
            "A minimum of 12 credits is required. You need 6 more credits.",
        ),
        _req(
            "conc.core",
            "Concentration Core",
            CourseListRule(kind="course_list", count=1, count_unit="courses", from_=["NR 4500"]),
            "Still needed: 1 Class in NR 4500",
        ),
    )
    state = derive_state(audit)
    planned = student_term(audit, state)
    assert "conc.core" in planned.open_requirements
    titles = [t for t, _ in unplanned(audit, state, planned, skip="bs_total")]
    assert "Total Concentration Credits" not in titles  # its courses are what get planned
