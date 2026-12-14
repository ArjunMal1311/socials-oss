import dataclasses
from typing import List, Optional

import pytest

from socials.utils.graph import END, Graph, WorkflowError


@dataclasses.dataclass
class S:
    draft: Optional[str] = None
    problems: List[str] = dataclasses.field(default_factory=list)
    attempts: int = 0
    result: str = "running"


def build(good_on: int, max_attempts: int = 3, max_steps: int = 50) -> Graph:
    def generate(s):
        return {"draft": f"v{s.attempts + 1}", "attempts": s.attempts + 1}

    def validate(s):
        return {"problems": [] if s.attempts >= good_on else ["bad"]}

    def save(s):
        return {"result": "saved"}

    def refuse(s):
        return {"result": "refused"}

    def after_validate(s):
        if not s.problems:
            return "save"
        return "generate" if s.attempts < max_attempts else "refuse"

    return Graph(
        nodes={"generate": generate, "validate": validate, "save": save, "refuse": refuse},
        edges={"generate": "validate", "validate": after_validate, "save": END, "refuse": END},
        start="generate",
        max_steps=max_steps,
    )


def test_passes_first_time():
    state, trace = build(good_on=1).run(S())
    assert state.result == "saved" and state.attempts == 1
    assert [t["node"] for t in trace] == ["generate", "validate", "save"]


def test_loops_back_then_passes():
    state, trace = build(good_on=2).run(S())
    assert state.result == "saved" and state.attempts == 2
    assert [t["node"] for t in trace] == ["generate", "validate", "generate", "validate", "save"]


def test_gives_up_after_budget():
    state, trace = build(good_on=99, max_attempts=3).run(S())
    assert state.result == "refused" and state.attempts == 3
    assert trace[-1]["node"] == "refuse"


def test_max_steps_stops_a_runaway_loop():
    with pytest.raises(WorkflowError, match="max_steps"):
        build(good_on=99, max_attempts=10 ** 6, max_steps=7).run(S())


def test_a_node_error_propagates():
    def boom(s):
        raise ValueError("nope")

    g = Graph(nodes={"a": boom}, edges={"a": END}, start="a")
    with pytest.raises(ValueError):
        g.run(S())


def test_trace_lists_every_node_in_order():
    _state, trace = build(good_on=1).run(S())
    assert [t["node"] for t in trace][-1] == "save" and trace[-1]["next"] == END


def test_node_returning_unknown_field_is_rejected():
    g = Graph(nodes={"a": lambda s: {"nope": 1}}, edges={"a": END}, start="a")
    with pytest.raises(WorkflowError, match="not in the state"):
        g.run(S())


def test_validate_catches_bad_wiring():
    with pytest.raises(WorkflowError, match="no outgoing edge"):
        Graph(nodes={"a": lambda s: {}}, edges={}, start="a").run(S())
    with pytest.raises(WorkflowError, match="unknown node"):
        Graph(nodes={"a": lambda s: {}}, edges={"a": "ghost"}, start="a").run(S())


def test_router_returning_unknown_node_is_rejected():
    g = Graph(nodes={"a": lambda s: {}}, edges={"a": lambda s: "ghost"}, start="a")
    with pytest.raises(WorkflowError, match="unknown node"):
        g.run(S())
