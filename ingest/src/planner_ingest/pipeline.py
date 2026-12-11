"""Audit PDF -> validated extraction: layout pass, LLM structuring, deterministic checks."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from planner_ingest.config import load_school_config
from planner_ingest.extraction import AuditException, ExtractedAudit, llm_output_schema
from planner_ingest.ids import requirement_ids
from planner_ingest.layout import AuditLayout, Block, parse_layout
from planner_ingest.prompts.loader import extraction_system_prompt
from planner_ingest.render import render_for_llm
from planner_ingest.validate import (
    Issue,
    finalize,
    missing_requirement_ids,
    review_items,
)
from planner_llm import JsonRequest, LLMError, LLMGateway

PURPOSE = "audit_extraction"
MAX_FOLLOW_UPS = 2  # targeted re-asks for requirements the model left out
# A long audit is read in parts at once: the model's time goes into writing the JSON, so the
# wait becomes the longest part instead of the sum. Short audits stay one request.
PART_CHARS = 4500
MAX_PARTS = 6


@dataclass
class ExtractionResult:
    audit: ExtractedAudit
    issues: list[Issue]
    layout_warnings: list[str] = field(default_factory=list)

    def report(self) -> dict[str, Any]:
        return {
            "audit": self.audit.model_dump(mode="json", by_alias=True),
            "issues": [issue.__dict__ for issue in self.issues],
            "layout_warnings": self.layout_warnings,
            "needs_review": [r.req_id for r in review_items(self.audit, self.issues)],
        }


Part = tuple[list[Block], tuple[int, int] | None]  # blocks, (n, total); None: the whole audit


def extraction_request(
    layout: AuditLayout, blocks: list[Block] | None = None, part: tuple[int, int] | None = None
) -> JsonRequest:
    return JsonRequest(
        purpose=PURPOSE,
        system=extraction_system_prompt(),
        user=render_for_llm(layout, blocks, part),
        schema=llm_output_schema(),
        max_tokens=64000,
        # The layout pass already gives every block and row its id, icon status and course
        # lines, and validation rebuilds courses from the PDF, so the model mostly copies
        # text into shape: low effort read the real audit as accurately in a third the time.
        effort="low",
    )


def follow_up_request(
    layout: AuditLayout,
    missing: list[str],
    blocks: list[Block] | None = None,
    part: tuple[int, int] | None = None,
) -> JsonRequest:
    first = extraction_request(layout, blocks, part)
    ask = "\n".join(f"- {req_id}" for req_id in missing)
    note = (
        "\nYOUR PREVIOUS ANSWER LEFT OUT THESE REQUIREMENTS. Return exactly these, one per "
        "req_id, in `requirements`. The other arrays may be empty.\n"
    )
    return JsonRequest(**{**first.__dict__, "user": first.user + note + ask + "\n"})


def _parse(raw: dict[str, Any]) -> ExtractedAudit:
    try:
        return ExtractedAudit.model_validate(raw)
    except ValidationError as exc:
        raise LLMError(f"extraction does not match the output schema: {exc}") from exc


def _merge(audit: ExtractedAudit, extra: ExtractedAudit, missing: list[str]) -> ExtractedAudit:
    """Add the follow-up's answers for missing ids only, never replacing first-pass answers."""
    wanted = set(missing)
    added = [r for r in extra.requirements if r.req_id in wanted]
    return audit.model_copy(update={"requirements": [*audit.requirements, *added]})


def split(layout: AuditLayout) -> list[Part]:
    """The audit's blocks in document order, grouped into parts of about PART_CHARS."""
    sizes = [len(render_for_llm(layout, [b])) for b in layout.blocks]
    total = sum(sizes)
    if total <= PART_CHARS or len(layout.blocks) < 2:
        return [(layout.blocks, None)]
    target = max(PART_CHARS, total / MAX_PARTS)
    groups: list[list[Block]] = [[]]
    size = 0
    for block, n in zip(layout.blocks, sizes, strict=True):
        if groups[-1] and size + n > target:
            groups.append([])
            size = 0
        groups[-1].append(block)
        size += n
    return [(g, (i + 1, len(groups))) for i, g in enumerate(groups)]


def _ask(gateway: LLMGateway, requests: list[JsonRequest]) -> list[ExtractedAudit]:
    """All requests at once (the gateway's HTTP client is thread-safe)."""
    if len(requests) == 1:
        return [_parse(gateway.complete_json(requests[0]))]
    with ThreadPoolExecutor(max_workers=len(requests)) as pool:
        return [_parse(raw) for raw in pool.map(gateway.complete_json, requests)]


def combine(parts: list[ExtractedAudit]) -> ExtractedAudit:
    """One audit from the parts' answers: requirements and exceptions joined, each course once
    (with every requirement any part applied it to), student facts from the first that has them."""
    first = parts[0]
    student = first.student.model_copy(
        update={
            name: next((getattr(p.student, name) for p in parts if getattr(p.student, name)), None)
            for name in type(first.student).model_fields
            if not getattr(first.student, name)
        }
    )
    courses: dict[tuple[str, str | None, str], Any] = {}
    for course in (c for p in parts for c in p.courses_taken):
        key = (course.code, course.term, course.status)
        if key in courses:
            seen = courses[key]
            ids = list(dict.fromkeys([*seen.applied_to_req_ids, *course.applied_to_req_ids]))
            courses[key] = seen.model_copy(update={"applied_to_req_ids": ids})
        else:
            courses[key] = course
    requirements = {r.req_id: r for p in reversed(parts) for r in p.requirements}
    order = list(dict.fromkeys(r.req_id for p in parts for r in p.requirements))
    return ExtractedAudit(
        student=student,
        courses_taken=list(courses.values()),
        courses_not_used=list({c.code: c for p in parts for c in p.courses_not_used}.values()),
        requirements=[requirements[i] for i in order],
        exceptions=_exceptions(parts),
        parse_notes=[n for p in parts for n in p.parse_notes],
    )


def _exceptions(parts: list[ExtractedAudit]) -> list[AuditException]:
    """Each exception once: the audit lists them inside their block and again in its
    Exceptions table, so two parts can both report one, worded a little differently
    ("Force Complete:" / "Exception by: ... Apply NR 4500 here."). Two count as the same when
    one's letters contain the other's; the copy tied to a requirement wins."""

    def key(e: AuditException) -> str:
        return "".join(ch for ch in e.text.casefold() if ch.isalnum())

    kept: list[AuditException] = []
    for e in (e for p in parts for e in p.exceptions):
        same = next((i for i, k in enumerate(kept) if key(k) in key(e) or key(e) in key(k)), None)
        if same is None:
            kept.append(e)
        elif e.applies_to_req_id and not kept[same].applies_to_req_id:
            kept[same] = e
    return kept


def _part_ids(layout: AuditLayout, blocks: list[Block]) -> set[str]:
    ids = requirement_ids(layout)
    keys = [b.block_id for b in blocks] + [r.row_id for b in blocks for r in b.rows]
    return {ids[k] for k in keys if k in ids}


def extract_audit(pdf_path: Path, gateway: LLMGateway, school: str = "uvm") -> ExtractionResult:
    config = load_school_config(school)
    layout = parse_layout(pdf_path, config)
    parts = split(layout)
    whole = len(parts) == 1  # one request, exactly as before splitting existed
    requests = [
        extraction_request(layout) if whole else extraction_request(layout, blocks, part)
        for blocks, part in parts
    ]
    audit = combine(_ask(gateway, requests))
    for _ in range(MAX_FOLLOW_UPS):
        missing = missing_requirement_ids(audit, layout)
        if not missing:
            break
        asks = []
        for blocks, part in parts:
            here = missing if whole else [m for m in missing if m in _part_ids(layout, blocks)]
            if here:
                asks.append(
                    follow_up_request(layout, here)
                    if whole
                    else follow_up_request(layout, here, blocks, part)
                )
        if not asks:
            break
        for extra in _ask(gateway, asks):
            audit = _merge(audit, extra, missing)
    final, issues = finalize(audit, layout, config)
    return ExtractionResult(final, issues, layout.warnings)
