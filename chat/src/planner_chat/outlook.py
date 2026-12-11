"""Graduation outlook: "can I graduate in two semesters?", answered from the audit.

Only arithmetic on audit facts (credits still needed, the open requirements' stated amounts)
and the full-time band; no course-by-course plan, which needs offerings this system doesn't
have beyond the target term. Every number in the reply is one of those facts or a division.
"""

from __future__ import annotations

import math
import re

from planner_chat.answers import term_name
from planner_solver.domain import RequirementTarget

COURSE_CREDITS = 3  # a "1 course" requirement, for a rough total
_NUMBERS = {"a": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "eight": 8}
_COUNT = r"(\d+|a|one|two|three|four|five|six|eight)"
_SEMESTERS = re.compile(rf"\b{_COUNT}\s+(?:more\s+)?(?:semesters?|terms?)\b", re.I)
_YEARS = re.compile(rf"\b{_COUNT}\s+(?:more\s+)?years?\b", re.I)
_BY_TERM = re.compile(
    r"\b(?:by|in|before|end of)\s+(?:the\s+)?(spring|fall)\s+(?:of\s+)?(\d{4})\b", re.I
)


def _number(word: str) -> int:
    return int(word) if word.isdigit() else _NUMBERS[word.lower()]


def terms_from(target: str, count: int) -> list[str]:
    """Fall and spring terms from the target term on: '2027SP', 3 -> 2027SP, 2027FA, 2028SP."""
    match = re.fullmatch(r"(\d{4})(SP|FA)", target)
    if not match:
        return []
    year, season = int(match.group(1)), match.group(2)
    out = []
    for _ in range(count):
        out.append(f"{year}{season}")
        year, season = (year, "FA") if season == "SP" else (year + 1, "SP")
    return out


def semesters_asked(text: str, target: str) -> int | None:
    """How many semesters, counting the target term, a question is about; None if it doesn't
    say. 'two semesters' -> 2, 'a year' -> 2, 'by spring 2028' from Spring 2027 -> 3."""
    if m := _SEMESTERS.search(text):
        return max(1, _number(m.group(1)))
    if m := _YEARS.search(text):
        return 2 * max(1, _number(m.group(1)))
    if m := _BY_TERM.search(text):
        goal = f"{m.group(2)}{'SP' if m.group(1).lower() == 'spring' else 'FA'}"
        terms = terms_from(target, 12)
        return terms.index(goal) + 1 if goal in terms else None
    return None


def requirement_credits(targets: dict[str, RequirementTarget]) -> float:
    """The open requirements' stated amounts, in credits (a course counted as 3)."""
    total = 0.0
    for t in targets.values():
        amount = t.needed if t.needed is not None else 1
        total += amount if t.unit == "credits" else amount * COURSE_CREDITS
    return total


def _plural(n: float, word: str) -> str:
    return f"{n:g} {word}{'' if n == 1 else 's'}"


def outlook(
    *,
    semesters: int | None,
    target: str,
    remaining: float | None,
    required: float | None,
    targets: dict[str, RequirementTarget],
    load: tuple[float, float],
) -> str:
    low, high = load
    open_credits = requirement_credits(targets)
    need = remaining if remaining is not None else open_credits
    lines: list[str] = []
    if remaining is not None:
        goal = f" to reach {required:g}" if required else ""
        lines.append(
            f"Your audit says you need {_plural(remaining, 'more credit')}{goal} "
            "(courses in progress already count)."
        )
    else:
        lines.append(
            "Your audit doesn't show how many credits you still need in total, so this goes by "
            "your open requirements."
        )
    if targets:
        lines.append(
            f"You have {_plural(len(targets), 'requirement')} still open, about "
            f"{_plural(open_credits, 'credit')} by the amounts your audit lists (a course "
            f"counted as {COURSE_CREDITS})."
        )
        if remaining is not None and open_credits > remaining:
            lines[-1] += (
                " That's more than the credits left, so the requirements set the pace (a course "
                "that counts for two of them would lower it)."
            )
        need = max(need, open_credits)

    if semesters is None:
        fastest = max(1, math.ceil(need / high))
        lines.append(
            f"At the most a term allows ({high:g} credits), that's at least "
            f"{_plural(fastest, 'semester')}; at a full-time {low:g} a term, "
            f"{_plural(max(1, math.ceil(need / low)), 'semester')}."
        )
    else:
        terms = terms_from(target, semesters)
        named = f" ({', '.join(term_name(t) for t in terms)})" if terms else ""
        room = semesters * high
        if need <= room:
            per_term = math.ceil(need / semesters)
            lines.append(
                f"In {_plural(semesters, 'semester')}{named} you can take up to {room:g} credits "
                f"at {high:g} a term, so on paper, yes: about {per_term:g} credits a term would "
                "cover it."
            )
        else:
            fastest = math.ceil(need / high)
            lines.append(
                f"That's more than the {room:g} credits you can take in "
                f"{_plural(semesters, 'semester')}{named} at {high:g} a term, so you'd need at "
                f"least {_plural(fastest, 'semester')}, or summer courses."
            )
    lines.append(
        "Whether it really works also depends on which courses are offered each term and their "
        f"prerequisites. I can only check {term_name(target)}'s sections, so confirm the plan with "
        "your advisor."
    )
    return "\n\n".join(lines)
