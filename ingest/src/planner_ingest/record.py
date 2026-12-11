"""The student's audit as the web's "My audit" page shows it: programs, requirements with
their status, and courses by term. Read straight from the extraction and derive_state (no
LLM, nothing inferred); a requirement shows the courses the audit itself applied to it.
"""

from __future__ import annotations

import re
from typing import Any

from planner_ingest.extraction import ExtractedAudit
from planner_ingest.state import StudentState

_SEASONS = {"winter": 0, "spring": 1, "summer": 2, "fall": 3}
_POINTER = re.compile(r"^(?:Still needed:\s*)?See\b.*\bsection\b", re.I)  # "See Minor section"
_STATE = {
    "satisfied": "done",
    "provisionally_satisfied": "in_progress",  # done once in-progress courses are graded
    "open": "open",
    "not_applicable": "done",
}


def _term_key(term: str | None) -> tuple[int, int]:
    """'Fall 2025' -> (2025, 3); unknown terms sort last."""
    match = re.match(r"(?i)\s*(winter|spring|summer|fall)\s+(\d{4})", term or "")
    if not match:
        return (9999, 9)
    return int(match.group(2)), _SEASONS[match.group(1).lower()]


def _grade(raw: str | None) -> str | None:
    """'B logic=' -> 'B': only the grade token the audit printed."""
    token = (raw or "").split()
    return token[0] if token else None


def _plain(text: str | None) -> str | None:
    """'Still needed: 1 Class in @ @ with attribute = AH1' -> '1 Class in any AH1 course'."""
    if not text:
        return None
    text = re.sub(r"^\s*Still needed:\s*", "", " ".join(text.split()))
    return re.sub(r"@ @ with attribute\s*=\s*([A-Z0-9]+)", r"any \1 course", text)


def audit_record(audit: ExtractedAudit, state: StudentState) -> dict[str, Any]:
    s = audit.student
    by_id = {r.req_id: r for r in audit.requirements}
    parents = {r.parent_id for r in state.requirements if r.parent_id}
    applied: dict[str, list[str]] = {}
    for c in audit.courses_taken:
        for rid in c.applied_to_req_ids:
            applied.setdefault(rid, []).append(c.code)

    groups: dict[str, list[dict[str, Any]]] = {}
    group_state: dict[str, list[str]] = {}
    for status in state.requirements:
        req = by_id[status.req_id]
        group = req.program or by_id[status.req_id.split(".")[0]].title
        top = "." not in status.req_id and status.req_id in parents
        if top or _POINTER.match(req.still_needed_text or ""):
            continue  # the block itself is the heading; "See X section" repeats another block
        shown = _STATE[status.state]
        group_state.setdefault(group, []).append(shown)
        courses = list(dict.fromkeys([*req.satisfied_by, *applied.get(req.req_id, [])]))
        groups.setdefault(group, []).append(
            {
                "title": req.title.strip().rstrip(":"),
                "status": shown,
                "depth": max(0, status.req_id.count(".") - 1),
                "group": status.req_id in parents,  # has its own rows below it
                "courses": courses,
                "still_needed": None if shown == "done" else _plain(req.still_needed_text),
            }
        )

    def overall(states: list[str]) -> str:
        if "open" in states:
            return "open"
        return "in_progress" if "in_progress" in states else "done"

    seen: set[tuple[str, str | None]] = set()
    terms: dict[str, list[dict[str, Any]]] = {}
    for c in sorted(audit.courses_taken, key=lambda c: _term_key(c.term)):
        if (c.code, c.term) in seen:
            continue
        seen.add((c.code, c.term))
        terms.setdefault(c.term or "Other", []).append(
            {
                "code": c.code,
                "title": c.title,
                "credits": c.credits,
                "grade": None if c.status != "complete" else _grade(c.grade),
                "status": c.status,
            }
        )

    return {
        "programs": [{"type": p.type, "name": p.name} for p in s.programs],
        "catalog_year": s.catalog_year,
        "gpa": s.overall_gpa,
        "blocks": [
            {"title": title, "status": overall(group_state[title]), "requirements": rows}
            for title, rows in groups.items()
        ],
        "terms": [{"term": t, "courses": cs} for t, cs in terms.items()],
        "not_counted": [{"code": c.code, "reason": c.reason_text} for c in audit.courses_not_used],
    }
