import json
from pathlib import Path

import pytest
from synth_degreeworks import sample_audit

from planner_ingest.config import load_school_config
from planner_ingest.layout import parse_layout
from planner_ingest.pipeline import extract_audit, extraction_request
from planner_ingest.prompts.loader import extraction_system_prompt
from planner_llm import CacheMiss, CacheMode, JsonRequest, LLMError, LLMGateway

FIXTURE = Path(__file__).parent / "fixtures" / "synthetic_extraction.json"
DOCS = Path(__file__).resolve().parents[2] / "docs" / "audit-extraction-prompt.md"


class StubProvider:
    name = "stub"

    def __init__(self, text: str) -> None:
        self.text = text
        self.requests: list[JsonRequest] = []

    def complete_json(self, request: JsonRequest, model: str) -> str:
        self.requests.append(request)
        return self.text


def test_packaged_prompt_matches_docs_verbatim() -> None:
    doc = DOCS.read_text(encoding="utf-8")
    body = doc[doc.index("\n---\n") + 5 : doc.index("\n---\n\n# Downstream")].strip()
    assert extraction_system_prompt().startswith(body + "\n")


def test_end_to_end_with_record_then_replay(tmp_path: Path) -> None:
    pdf = sample_audit(tmp_path / "audit.pdf")
    provider = StubProvider(FIXTURE.read_text())
    recorder = LLMGateway(provider, "model-x", tmp_path / "cache", CacheMode.RECORD)
    first = extract_audit(pdf, recorder)
    assert first.issues == []

    replayer = LLMGateway(StubProvider("unused"), "model-x", tmp_path / "cache", CacheMode.REPLAY)
    second = extract_audit(pdf, replayer)
    assert second.report() == first.report()
    assert "Example" not in provider.requests[0].user  # student name never sent


def test_replay_without_cassette_fails_loudly(tmp_path: Path) -> None:
    pdf = sample_audit(tmp_path / "audit.pdf")
    gateway = LLMGateway(StubProvider("{}"), "m", tmp_path / "cache", CacheMode.REPLAY)
    with pytest.raises(CacheMiss):
        extract_audit(pdf, gateway)


def test_schema_violation_is_an_llm_error(tmp_path: Path) -> None:
    pdf = sample_audit(tmp_path / "audit.pdf")
    broken = json.loads(FIXTURE.read_text())
    broken["requirements"][0]["status"] = "done"
    gateway = LLMGateway(StubProvider(json.dumps(broken)), "m", tmp_path / "c", CacheMode.LIVE)
    with pytest.raises(LLMError):
        extract_audit(pdf, gateway)


def test_request_is_structured_and_strict(tmp_path: Path) -> None:
    layout = parse_layout(sample_audit(tmp_path / "a.pdf"), load_school_config("uvm"))
    request = extraction_request(layout)
    assert request.schema["additionalProperties"] is False
    assert "rule_0" in request.schema["$defs"]
    assert request.user.startswith("AUDIT SUMMARY")


class SequenceProvider:
    """Returns one canned response per call, in order."""

    name = "sequence"

    def __init__(self, texts: list[str]) -> None:
        self.texts = texts
        self.requests: list[JsonRequest] = []

    def complete_json(self, request: JsonRequest, model: str) -> str:
        self.requests.append(request)
        return self.texts[len(self.requests) - 1]


def test_rendered_input_carries_deterministic_req_ids(tmp_path: Path) -> None:
    layout = parse_layout(sample_audit(tmp_path / "a.pdf"), load_school_config("uvm"))
    user = extraction_request(layout).user
    assert "BLOCK [req_id: bachelor_science_test] Bachelor of Science, TEST" in user
    assert "[req_id: bachelor_science_test.choose_one_track.track_1.calculus_i]" in user
    assert "[req_id: electives]" not in user  # listing blocks are not requirements


def test_omitted_requirements_are_requested_again(tmp_path: Path) -> None:
    pdf = sample_audit(tmp_path / "audit.pdf")
    full = json.loads(FIXTURE.read_text())
    seminar = next(r for r in full["requirements"] if r["title"] == "Senior Seminar")
    first = {**full, "requirements": [r for r in full["requirements"] if r is not seminar]}
    seminar = {**seminar, "req_id": "bachelor_science_test.senior_seminar"}
    second = {**full, "courses_taken": [], "requirements": [seminar]}
    provider = SequenceProvider([json.dumps(first), json.dumps(second)])
    gateway = LLMGateway(provider, "m", tmp_path / "c", CacheMode.LIVE)

    result = extract_audit(pdf, gateway)
    assert result.issues == []
    assert len(provider.requests) == 2
    assert "bachelor_science_test.senior_seminar" in provider.requests[1].user
    ids = [r.req_id for r in result.audit.requirements]
    assert ids.count("bachelor_science_test.senior_seminar") == 1


def test_a_short_audit_is_one_request_and_a_long_one_is_read_in_parts(tmp_path: Path) -> None:
    from planner_ingest import pipeline

    layout = parse_layout(sample_audit(tmp_path / "a.pdf"), load_school_config("uvm"))
    assert [part for _, part in pipeline.split(layout)] == [None]  # unchanged request

    small = pipeline.PART_CHARS
    try:
        pipeline.PART_CHARS = 400
        parts = pipeline.split(layout)
    finally:
        pipeline.PART_CHARS = small
    assert len(parts) > 1 and [p[1] for p in parts][0] == (1, len(parts))
    blocks = [b.block_id for group, _ in parts for b in group]
    assert blocks == [b.block_id for b in layout.blocks]  # every block once, in order
    user = pipeline.extraction_request(layout, *parts[1]).user
    assert user.startswith(f"PART 2 OF {len(parts)}") and "AUDIT SUMMARY" in user


def test_parts_combine_into_one_audit(tmp_path: Path) -> None:
    from planner_ingest.extraction import ExtractedAudit
    from planner_ingest.pipeline import combine

    full = ExtractedAudit.model_validate(json.loads(FIXTURE.read_text()))
    half = len(full.requirements) // 2
    course = full.courses_taken[0]
    a = full.model_copy(
        update={
            "requirements": full.requirements[:half],
            "courses_taken": [course.model_copy(update={"applied_to_req_ids": ["x"]})],
        }
    )
    b = full.model_copy(
        update={
            "requirements": full.requirements[half:],
            "courses_taken": [course.model_copy(update={"applied_to_req_ids": ["y"]})],
        }
    )
    merged = combine([a, b])
    assert [r.req_id for r in merged.requirements] == [r.req_id for r in full.requirements]
    assert len(merged.courses_taken) == 1
    assert merged.courses_taken[0].applied_to_req_ids == ["x", "y"]
    assert len(merged.exceptions) == len({e.text for e in full.exceptions})


def test_withdrawn_courses_are_never_counted_as_taken(tmp_path: Path) -> None:
    from planner_ingest.validate import deterministic_courses

    config = load_school_config("uvm")
    layout = parse_layout(sample_audit(tmp_path / "a.pdf"), config)
    every = deterministic_courses(layout, config, {})
    grade = next(c.grade for c in every if c.status == "complete")
    withdrawn = config.model_copy(update={"withdrawn_grades": [grade]})  # pretend it's a W
    kept = deterministic_courses(layout, withdrawn, {})
    assert kept and all(c.grade != grade for c in kept)
    assert config.withdrawn_grades == ["W"]


def test_an_exception_reported_by_two_parts_is_kept_once() -> None:
    from planner_ingest.extraction import AuditException, ExtractedAudit
    from planner_ingest.pipeline import combine

    def exc(text: str, req: str | None = None) -> AuditException:
        return AuditException(text=text, applies_to_req_id=req, source_quote=text)

    base = ExtractedAudit.model_validate(json.loads(FIXTURE.read_text()))
    a = base.model_copy(update={"exceptions": [exc("Apply NR 4500 here.", "focus")]})
    b = base.model_copy(
        update={
            "requirements": [],
            "exceptions": [
                exc("Exception by: Aguek On: 11/18/2024 Apply Here: Apply NR 4500 here."),
                exc("Apply NR 450 here."),  # a different course
            ],
        }
    )
    kept = combine([a, b]).exceptions
    assert [(e.text, e.applies_to_req_id) for e in kept] == [
        ("Apply NR 4500 here.", "focus"),
        ("Apply NR 450 here.", None),
    ]
