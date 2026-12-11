"""The graduation outlook: arithmetic on audit facts, never a guess."""

from planner_chat.outlook import outlook, requirement_credits, semesters_asked, terms_from
from planner_solver.domain import RequirementTarget


def target(needed: float | None, unit: str) -> RequirementTarget:
    return RequirementTarget(title="r", selectors=(), needed=needed, unit=unit)


def test_terms_run_spring_fall_from_the_target() -> None:
    assert terms_from("2027SP", 3) == ["2027SP", "2027FA", "2028SP"]
    assert terms_from("2027FA", 2) == ["2027FA", "2028SP"]


def test_the_question_says_how_many_semesters() -> None:
    assert semesters_asked("can I graduate in two semesters?", "2027SP") == 2
    assert semesters_asked("can I finish in a year", "2027SP") == 2
    assert semesters_asked("can I graduate by spring 2028?", "2027SP") == 3
    assert semesters_asked("when will I graduate?", "2027SP") is None


def test_requirements_count_a_course_as_three_credits() -> None:
    assert requirement_credits({"a": target(2, "courses"), "b": target(4, "credits")}) == 10


def test_enough_room_says_yes_on_paper_and_the_load_it_takes() -> None:
    text = outlook(
        semesters=2, target="2027SP", remaining=34, required=120, targets={}, load=(12, 19)
    )
    assert "34 more credits to reach 120" in text
    assert "up to 38 credits at 19 a term" in text and "about 17 credits a term" in text


def test_too_little_room_says_how_many_semesters_it_takes() -> None:
    text = outlook(
        semesters=2, target="2027SP", remaining=76, required=120, targets={}, load=(12, 19)
    )
    assert "more than the 38 credits" in text and "at least 4 semesters" in text


def test_open_requirements_set_the_pace_when_they_need_more_than_the_credits_left() -> None:
    targets = {f"r{i}": target(1, "courses") for i in range(5)}  # about 15 credits
    text = outlook(
        semesters=None, target="2027SP", remaining=9, required=120, targets=targets, load=(12, 19)
    )
    assert "That's more than the credits left" in text
    assert "at least 1 semester" in text and "2 semesters" in text  # 15 at 19, then at 12
