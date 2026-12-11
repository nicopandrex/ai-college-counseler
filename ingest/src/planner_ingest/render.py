"""Render the deterministic layout as the LLM's input (the user message).

Every line is document text; the only additions are structural tags the system prompt
explains: block headers, the icon status read from the vector icon, nesting by indentation,
and `COURSE` lines with columns separated by `|`.
"""

from __future__ import annotations

from planner_ingest.ids import requirement_ids
from planner_ingest.layout import AuditLayout, Block, CourseLine, Row


def _course(course: CourseLine) -> str:
    credits = "" if course.credits is None else f"{course.credits:g}"
    if course.in_progress_marker:
        credits = f"({credits})"
    parts = [course.code, course.title, course.grade, credits, course.term]
    if course.repeated:
        parts.append(f"repeated: {course.repeated}")
    line = "COURSE " + " | ".join(parts)
    if course.satisfied_by:
        line += f" || {course.satisfied_by}"
    return line


def _row(row: Row, req_id: str) -> list[str]:
    pad = "  " * (row.level or 0)
    tag = f"[req_id: {req_id}] [icon: {row.icon_status}]" if row.icon_status else "[no icon]"
    lines = [f"{pad}ROW {tag} {row.label}".rstrip()]
    if row.content:
        lines.append(f"{pad}    {' '.join(row.content)}")
    lines.extend(f"{pad}    {_course(c)}" for c in row.courses)
    return lines


PART_NOTE = (
    "PART {n} OF {total}. The audit was split into parts that are read separately. This part "
    "holds only the blocks below; the AUDIT SUMMARY is repeated in every part. Extract the "
    "requirements, courses, exceptions and not-used courses shown in THIS part only, and fill "
    "`student` from the AUDIT SUMMARY."
)


def render_for_llm(
    layout: AuditLayout, blocks: list[Block] | None = None, part: tuple[int, int] | None = None
) -> str:
    """The whole audit, or (`blocks`, `part`) one part of it for a parallel read."""
    ids = requirement_ids(layout)
    out = [PART_NOTE.format(n=part[0], total=part[1]), ""] if part else []
    out.append("AUDIT SUMMARY")
    out.extend(f"{label}: {value}" for label, value in layout.summary.items())
    for block in layout.blocks if blocks is None else blocks:
        out.append("")
        if block.status_text:
            tag = f"[req_id: {ids[block.block_id]}] "
            out.append(f"BLOCK {tag}{block.title} [block status: {block.status_text}]")
        else:
            out.append(f"BLOCK {block.title} [course listing]")
        out.extend(f"    {info}" for info in block.info)
        for row in block.rows:
            out.extend(_row(row, ids[row.row_id]))
    if layout.warnings:
        out.append("")
        out.append("EXTRACTION WARNINGS")
        out.extend(f"- {w}" for w in layout.warnings)
    return "\n".join(out) + "\n"
