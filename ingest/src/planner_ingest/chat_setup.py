"""Audit + UVM term data -> a ready ChatSession. Shared by the CLI and the web API."""

from __future__ import annotations

import os
import re
from pathlib import Path

from planner_chat.phrasing import PURPOSE as PHRASE
from planner_chat.phrasing import Phraser, instructor_names
from planner_chat.session import ChatSession, StudentFacts
from planner_chat.translator import PURPOSE as TRANSLATE
from planner_chat.translator import TranslatorContext
from planner_ingest.bridge import remaining_amount, student_term, unplanned
from planner_ingest.extraction import CreditTotalRule, ExtractedAudit, Requirement
from planner_ingest.pipeline import PURPOSE, extract_audit
from planner_ingest.record import audit_record
from planner_ingest.state import Assumptions, derive_state
from planner_ingest.uvm.parse import default_credit_range, load_capabilities, preferred_credit_range
from planner_ingest.uvm.store import DATA, load_term, soc_term
from planner_llm import LLMGateway
from planner_solver.domain import StudentTerm, TermData
from planner_solver.validation import SchoolCapabilities, ValidationContext

OUT_OF_SCOPE_LOG = Path(".planner/out_of_scope.jsonl")
# a made-up student for demos (no PDF, no LLM to read it); committed, no real person's data
SAMPLE_AUDIT = DATA / "sample_audit.json"


def sample_audit(path: Path = SAMPLE_AUDIT) -> ExtractedAudit:
    """The demo student, already in the shape an extracted audit has."""
    return ExtractedAudit.model_validate_json(path.read_text(encoding="utf-8"))


def read_audit(pdf: Path, gateway: LLMGateway | None = None) -> ExtractedAudit:
    return extract_audit(pdf, gateway or LLMGateway.from_env(PURPOSE)).audit


def derive(audit: ExtractedAudit, failed: tuple[str, ...], standing: str | None) -> StudentTerm:
    policy = "per_course" if failed else "assume_pass"
    assumptions = Assumptions(in_progress_policy=policy, failed_courses=failed)
    student = student_term(audit, derive_state(audit, assumptions))
    if standing:  # the student's own statement for the target term overrides the audit
        student = student.model_copy(update={"standing": standing})
    return student


def validation_context(
    term: TermData, audit: ExtractedAudit, student: StudentTerm
) -> ValidationContext:
    instructors: dict[str, set[str]] = {}
    for section in term.sections:
        instructors.setdefault(section.course, set()).update(section.instructors)
    return ValidationContext(
        course_codes=frozenset(term.courses),
        requirement_ids=frozenset(r.req_id for r in audit.requirements),
        unplannable_courses=student.unplannable_courses,
        capabilities=SchoolCapabilities(unavailable=load_capabilities()),
        default_credit_range=default_credit_range(),
        preferred_credit_range=preferred_credit_range(),
        course_status={c.code: c.status for c in audit.courses_taken},
        instructors={code: frozenset(names) for code, names in instructors.items()},
    )


def _degree_block(audit: ExtractedAudit) -> Requirement | None:
    """The degree's total-credit block: the largest credit total (others are residency or
    minor totals); a degree often repeats it in a header row with no "still needed" line."""
    totals = [r for r in audit.requirements if isinstance(r.rule, CreditTotalRule)]
    return max(totals, key=lambda r: (r.rule.count, r.still_needed_text is not None), default=None)  # type: ignore[union-attr]


def degree_total(audit: ExtractedAudit) -> tuple[float | None, float | None]:
    """(120, 76) from the degree's total-credit block: its count and the audit's own
    "you need 76 more credits". The largest credit total is the degree's; others are
    residency or minor totals."""
    block = _degree_block(audit)
    if block is None:
        return None, None
    needed, unit = remaining_amount(block.still_needed_text)
    if block.status == "complete":
        needed = 0.0
    return block.rule.count, needed if unit in (None, "credits") else None  # type: ignore[union-attr]


def facts(audit: ExtractedAudit) -> StudentFacts:
    s = audit.student
    required, remaining = degree_total(audit)
    state = derive_state(audit)
    block = _degree_block(audit)
    also = unplanned(audit, state, student_term(audit, state), block.req_id if block else None)
    return StudentFacts(
        also_needed=tuple(also),
        credits_required=required,
        credits_remaining=remaining,
        credits_earned=s.overall_credits_earned,
        credits_in_progress=s.overall_credits_in_progress,
        standing=re.sub(r"^\d+\s*-\s*", "", s.class_standing or "") or None,  # "03 - Junior"
        in_progress=tuple(
            sorted({c.code for c in audit.courses_taken if c.status == "in_progress"})
        ),
    )


def open_chat(
    audit: ExtractedAudit,
    term_code: str = "2027SP",
    standing: str | None = None,
    failed: tuple[str, ...] = (),
    gateway: LLMGateway | None = None,
    out_of_scope_log: Path | None = OUT_OF_SCOPE_LOG,
) -> ChatSession:
    term = load_term(soc_term(term_code))
    student = derive(audit, failed, standing)
    blocks = {r.req_id: r.title for r in audit.requirements if "." not in r.req_id}
    context = TranslatorContext(
        target_term=term_code,
        open_requirements=[
            (rid, f"{blocks.get(rid.split('.')[0], '')} › {t.title}")
            for rid, t in student.open_requirements.items()
        ],
        catalog=sorted((c.code, c.title) for c in term.courses.values()),
        in_progress=sorted(
            {(c.code, c.title or c.code) for c in audit.courses_taken if c.status == "in_progress"}
        ),
    )

    def what_if(extra: tuple[str, ...]) -> tuple[StudentTerm, ValidationContext]:
        changed = derive(audit, tuple(sorted({*failed, *extra})), standing)
        return changed, validation_context(term, audit, changed)

    return ChatSession(
        context,
        term,
        student,
        validation_context(term, audit, student),
        gateway or LLMGateway.from_env(TRANSLATE),
        out_of_scope_log,
        facts=facts(audit),
        what_if=what_if,
        record=audit_record(audit, derive_state(audit)),
        phraser=phraser(term),
    )


def phraser(term: TermData) -> Phraser | None:
    """Natural wording for replies (its own LLM budget); PLANNER_REWORD=0 shows the templates."""
    if os.environ.get("PLANNER_REWORD", "1") == "0":
        return None
    names = instructor_names([name for s in term.sections for name in s.instructors])
    return Phraser(LLMGateway.from_env(PHRASE), names)
