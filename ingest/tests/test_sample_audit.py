"""The committed demo student loads against the real term data and plans a full term."""

from pathlib import Path

from planner_ingest.chat_setup import open_chat, sample_audit
from planner_llm import CacheMode, JsonRequest, LLMGateway


class _NoLLM:
    name = "none"

    def complete_json(self, request: JsonRequest, model: str) -> str:
        raise AssertionError("opening the sample must not call an LLM")


def test_the_sample_student_is_marked_made_up_and_plans_a_full_term(tmp_path: Path) -> None:
    audit = sample_audit()
    assert "made up" in " ".join(audit.parse_notes)
    gateway = LLMGateway(_NoLLM(), "m", tmp_path, CacheMode.LIVE)
    chat = open_chat(audit, gateway=gateway, out_of_scope_log=None)
    chat.phraser = None
    open_ids = set(chat.student.open_requirements)
    assert {"cs_dsa", "ge_ah1", "ge_d1"} <= open_ids  # a major and open gen eds to show off
    chat.spec, _ = chat._validated(
        {
            "spec_version": "0.1",
            "mode": "term",
            "target_term": "2027SP",
            "restatement": "",
            "constraints": [],
            "clarifications": [],
            "out_of_scope": [],
        }
    )
    chat._solve()
    plan = chat._result.schedules[0]
    assert chat._result.status == "ok" and 12 <= plan.credits <= 19
    assert {"CS 2240", "CS 2210"} <= set(plan.courses)  # degree courses first
    assert plan.electives == []  # this student's requirements fill a full term on their own


def test_the_degree_total_comes_from_the_audits_own_words() -> None:
    from planner_ingest.chat_setup import facts

    f = facts(sample_audit())
    assert (f.credits_required, f.credits_remaining) == (120, 76)  # "you need 76 more credits"
