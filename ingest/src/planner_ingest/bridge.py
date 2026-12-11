"""Student state (derive_state) -> what the term solver needs (StudentTerm).

For an open requirement the courses that can satisfy it come from DegreeWorks' own
machine-generated "Still needed: N Classes/Credits in ..." line when present (deterministic),
otherwise from the extracted rule's course lists.
"""

from __future__ import annotations

import re

from planner_ingest.extraction import (
    AllOfRule,
    AnyOfRule,
    CourseListRule,
    CreditTotalRule,
    ExtractedAudit,
    GpaRule,
    Requirement,
    Rule,
    UnparsedRule,
)
from planner_ingest.state import StudentState
from planner_solver.domain import RequirementTarget, StudentTerm

_LIST = re.compile(
    r"^(?:Still needed:\s*)?\d+(?:\.\d+)?\s+(?:Classes|Class|Credits|Credit)\s+in\s+(.+)$", re.I
)
_AMOUNT = re.compile(
    r"^(?:Still needed:\s*)?(\d+(?:\.\d+)?)\s+(Classes|Class|Credits|Credit)\s+in\b", re.I
)
_EXCEPT_COURSE = re.compile(r"@ @ with discipline = ([A-Z]{2,5}) and course number = (\d{4}[A-Z]?)")
_SUBJECT = re.compile(r"^([A-Z]{2,5}|@) (.+)$")  # "@ 3@": any subject, 3000-level
_ATTRIBUTE_CODE = re.compile(r"[A-Z][A-Z0-9]{1,4}")  # D1, AH3, WIL2, GC1
_APPLY_HERE = re.compile(r"\bApply ([A-Z]{2,5} \d{4}[A-Z]?) here\b")
_MORE = re.compile(r"\bneed (\d+(?:\.\d+)?) more (credits?|class(?:es)?|courses?)\b", re.I)


def parse_still_needed(text: str | None) -> tuple[list[str], list[str]]:
    """(selectors, excluded course codes) from a 'Still needed: N ... in X or Y' line."""
    match = _LIST.search(" ".join((text or "").split()))
    if not match:
        return [], []
    body, _, exception = match.group(1).partition(" Except ")
    excluded = [f"{s} {n}" for s, n in _EXCEPT_COURSE.findall(exception)]
    if body.startswith("@ @ with attribute"):
        # "@ @ with attribute = D1 or D2" / "... = D1 or @ @ with attribute = D2"
        parts = body.replace("@ @ with attribute", "").split(" or ")
        codes = [p.strip().lstrip("=").strip() for p in parts]
        codes = [c for c in codes if _ATTRIBUTE_CODE.fullmatch(c)]
        return [f"@ @ with attribute = {c}" for c in dict.fromkeys(codes)], excluded
    selectors, subject = [], None
    for part in (p.strip() for p in body.split(" or ")):
        if m := _SUBJECT.match(part):
            subject = m.group(1)
            selectors.append(part)
        elif subject:
            selectors.append(f"{subject} {part}")
    return selectors, excluded


def needed_amount(text: str | None) -> tuple[float | None, str | None]:
    """(6.0, 'credits') from 'Still needed: 6 Credits in ...'; (None, None) if not stated."""
    match = _AMOUNT.match(" ".join((text or "").split()))
    if not match:
        return None, None
    return float(match.group(1)), "credits" if match.group(2).lower().startswith(
        "credit"
    ) else "courses"


def advisor_list(req_id: str, audit: ExtractedAudit, text: str | None) -> list[str]:
    """Courses an advisor approved for this requirement ("Apply NR 4500 here." exceptions).

    Self-designed concentrations have no "N Classes in ..." line: the advisor attaches each
    approved course as an exception on the block instead.
    """
    quoted = [e.text for e in audit.exceptions if e.applies_to_req_id == req_id]
    found = _APPLY_HERE.findall(" ".join([*quoted, text or ""]))
    return list(dict.fromkeys(found))


def remaining_amount(text: str | None) -> tuple[float | None, str | None]:
    """(12.0, 'credits') from '... You still need 12 more credits.'"""
    match = _MORE.search(" ".join((text or "").split()))
    if not match:
        return None, None
    unit = "credits" if match.group(2).lower().startswith("credit") else "courses"
    return float(match.group(1)), unit


def display_title(req_id: str, titles: dict[str, str]) -> str:
    """'Electives 15 credits › 6 additional credits from the following' (block omitted)."""
    parts = req_id.split(".")
    chain = [
        titles[".".join(parts[:i])]
        for i in range(2, len(parts) + 1)
        if ".".join(parts[:i]) in titles
    ]
    return " › ".join(t.strip().rstrip(":").strip() for t in chain) or titles.get(req_id, req_id)


STANDINGS = ("freshman", "sophomore", "junior", "senior", "graduate")


def standing_from(class_standing: str | None) -> str | None:
    """'03 - Junior' -> 'junior'. Only the audit's stated words; never inferred from credits."""
    words = (class_standing or "").casefold()
    found = [s for s in STANDINGS if s in words]
    return found[0] if len(found) == 1 else None


def _rule_selectors(rule: Rule) -> list[str]:
    if isinstance(rule, CourseListRule):
        return list(rule.from_)
    if isinstance(rule, AllOfRule | AnyOfRule):
        return [s for item in rule.items for s in _rule_selectors(item)]
    return []


_GENED_CODE = re.compile(r"\b([A-Z]{1,3}\d)\b")  # D1, AH3, GC1, WIL2: codes with a digit


def _gened_credits(req: Requirement) -> list[str]:
    """Attribute selectors from a gen-ed credit rule: '3 credits in D1 and 3 more in D1 or D2'."""
    if not isinstance(req.rule, CreditTotalRule):
        return []
    text = " ".join(x for x in (req.rule.constraints_text, req.title) if x)
    codes = dict.fromkeys(_GENED_CODE.findall(text))
    return [f"@ @ with attribute = {c}" for c in codes]


def _target(req: Requirement, audit: ExtractedAudit, title: str) -> RequirementTarget | None:
    selectors, excluded = parse_still_needed(req.still_needed_text)
    needed, unit = needed_amount(req.still_needed_text)
    if not selectors and isinstance(req.rule, UnparsedRule):
        selectors, excluded = parse_still_needed(req.rule.text)
        needed, unit = needed_amount(req.rule.text)
    if not selectors:
        selectors = _rule_selectors(req.rule)
        if isinstance(req.rule, CourseListRule):
            needed, unit = req.rule.count, req.rule.count_unit
    if not selectors:
        text = req.still_needed_text or (
            req.rule.text if isinstance(req.rule, UnparsedRule) else None
        )
        selectors = advisor_list(req.req_id, audit, text)
        needed, unit = remaining_amount(text)
    if not selectors:
        selectors = _gened_credits(req)
        needed, unit = remaining_amount(req.still_needed_text)
    if not selectors:
        return None
    return RequirementTarget(
        title=title,
        selectors=tuple(selectors),
        excluded=tuple(excluded),
        needed=needed,
        unit=unit,  # type: ignore[arg-type]
    )


def _open_leaves(audit: ExtractedAudit, state: StudentState) -> list[Requirement]:
    """Open requirements that aren't groups (a group is satisfied through its children)."""
    by_id = {r.req_id: r for r in audit.requirements}
    groups = {s.parent_id for s in state.requirements if s.parent_id}
    return [
        by_id[s.req_id] for s in state.requirements if s.state == "open" and s.req_id not in groups
    ]


def student_term(audit: ExtractedAudit, state: StudentState) -> StudentTerm:
    titles = {r.req_id: r.title for r in audit.requirements}
    targets: dict[str, RequirementTarget] = {}
    for req in _open_leaves(audit, state):
        if target := _target(req, audit, display_title(req.req_id, titles)):
            targets[req.req_id] = target
    return StudentTerm(
        counted_courses=state.counted_courses,
        unplannable_courses=state.unplannable_courses,
        open_requirements=targets,
        standing=standing_from(audit.student.class_standing),  # type: ignore[arg-type]
    )


_POINTER = re.compile(r"^(?:Still needed:\s*)?See\b.*\bsection\b", re.I)  # "See Minor section"


def unplanned(
    audit: ExtractedAudit, state: StudentState, planned: StudentTerm, skip: str | None = None
) -> list[tuple[str, str]]:
    """Open requirements the planner can't pick courses for, as (title, what's left).

    Shown to the student so nothing on the audit is silently dropped: credit totals of
    blocks with no course list, advisor-designed blocks with no list, and anything unparsed.
    `skip` is the degree's own total, which is shown on its own line. A block's own credit
    total ("Total Minor Credit Hours: 9 more") is left out when the block has requirements the
    planner picks courses for: those courses are what fill the total.
    """
    titles = {r.req_id: r.title for r in audit.requirements}
    planned_blocks = {rid.split(".")[0] for rid in planned.open_requirements}
    rows = []
    for req in _open_leaves(audit, state):
        if req.req_id in planned.open_requirements or req.req_id == skip:
            continue
        if isinstance(req.rule, GpaRule) or _POINTER.match(req.still_needed_text or ""):
            continue  # a GPA floor isn't planned; a pointer row repeats another block
        block = req.req_id.split(".")[0]
        inside = block != req.req_id and block in planned_blocks
        if isinstance(req.rule, CreditTotalRule) and inside:
            continue  # filled by the block's own requirements, which are planned
        amount, unit = remaining_amount(req.still_needed_text)
        if amount is None:
            amount, unit = needed_amount(req.still_needed_text)
        note = f"{amount:g} more {unit}" if amount is not None else "see your audit"
        rows.append((display_title(req.req_id, titles), note))
    return rows
