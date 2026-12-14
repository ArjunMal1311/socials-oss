"""A tiny state-graph runner: the one idea every ``*_graph.py`` file in this folder is built on.

How to read a graph
-------------------
* The **state** is a dataclass. It holds everything the run knows so far.
* A **node** is a function ``state -> dict``. It returns ONLY the fields it changed; the runner
  applies them to the state. A node never decides what runs next.
* An **edge** says what runs after a node. It is either the next node's name, or a *router*, a
  function ``state -> name`` that looks at the state and picks (this is how retries and branches work).
* ``END`` stops the run. A loop is just an edge that points backwards; ``max_steps`` stops a runaway.

``Graph.run`` returns ``(final_state, trace)``. The trace lists every node that ran, in order, with the
fields it changed and how long it took: handy to print when you want to see which path a run took.
"""
import dataclasses
import time
from typing import Any, Callable, Dict, List, Union

END = "END"  # the edge target that stops the run

Node = Callable[[Any], Dict[str, Any]]
Edge = Union[str, Callable[[Any], str]]


class WorkflowError(RuntimeError):
    """The graph is wired wrong, or a node/router broke the rules (not a failure of the work itself)."""


@dataclasses.dataclass
class Graph:
    nodes: Dict[str, Node]   # name -> function
    edges: Dict[str, Edge]   # name -> next node name, or a router that returns one
    start: str               # the node the run begins at
    max_steps: int = 50      # safety stop for loops

    def validate(self) -> None:
        """Catch wiring mistakes before anything runs: every node needs an edge and every edge a target."""
        if self.start not in self.nodes:
            raise WorkflowError(f"start node {self.start!r} is not a node")
        for name in self.nodes:
            if name not in self.edges:
                raise WorkflowError(f"node {name!r} has no outgoing edge")
        for name, edge in self.edges.items():
            if name not in self.nodes:
                raise WorkflowError(f"edge from unknown node {name!r}")
            if isinstance(edge, str) and edge != END and edge not in self.nodes:
                raise WorkflowError(f"edge {name!r} -> {edge!r} points at an unknown node")

    def run(self, state: Any):
        """Run from ``start`` until a node's edge says END. ``state`` must be a dataclass instance."""
        self.validate()
        valid_fields = {f.name for f in dataclasses.fields(state)}
        trace: List[Dict[str, Any]] = []
        node = self.start
        for step in range(1, self.max_steps + 1):
            began = time.time()

            # 1. run the node and apply the fields it changed
            changes = self.nodes[node](state) or {}
            unknown = set(changes) - valid_fields
            if unknown:
                raise WorkflowError(f"node {node!r} returned fields not in the state: {sorted(unknown)}")
            state = dataclasses.replace(state, **changes)

            # 2. ask the edge where to go next (a router sees the state AFTER this node's changes)
            edge = self.edges[node]
            next_node = edge(state) if callable(edge) else edge
            if next_node != END and next_node not in self.nodes:
                raise WorkflowError(f"router after {node!r} returned unknown node {next_node!r}")

            trace.append({"step": step, "node": node, "changed": sorted(changes), "next": next_node,
                          "seconds": round(time.time() - began, 3)})
            if next_node == END:
                return state, trace
            node = next_node
        raise WorkflowError(f"max_steps={self.max_steps} reached at node {node!r}; trace tail: "
                            f"{[t['node'] for t in trace[-6:]]}")
