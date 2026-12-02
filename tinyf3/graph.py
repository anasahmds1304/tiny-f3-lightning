"""F1 + F2 — shared computation graph with stable identities, one topological
plan, and downstream-only failure propagation.

The post: shared work is kept by giving each computation a stable identifier
derived from its operation, parameters, and input IDs; at startup one
topological execution plan is built, and a failed node marks only its
downstream nodes as not ready.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence


def computation_id(op: str, params: dict, input_ids: Sequence[str]) -> str:
    """Deterministic identity: op + canonicalized params + ordered inputs."""
    payload = json.dumps(
        {"op": op, "params": params, "inputs": list(input_ids)},
        sort_keys=True, separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


class CycleError(RuntimeError):
    pass


@dataclass
class Node:
    node_id: str
    op: str
    params: dict
    input_ids: List[str]
    status: str = "PENDING"            # PENDING | OK | FAILED | NOT_READY
    value: object = None
    error: Optional[str] = None


@dataclass
class Graph:
    nodes: Dict[str, Node] = field(default_factory=dict)

    def register(self, op: str, params: dict, input_ids: Sequence[str] = ()) -> str:
        """Register a computation; an identical one merges into the same node."""
        nid = computation_id(op, params, input_ids)
        if nid not in self.nodes:
            for dep in input_ids:
                if dep not in self.nodes:
                    raise KeyError(f"unknown input id {dep!r}")
            self.nodes[nid] = Node(nid, op, dict(params), list(input_ids))
        return nid

    # -- F2: one topological plan ------------------------------------------
    def plan(self, within: Optional[set] = None) -> List[str]:
        """Topological order (inputs first). `within` restricts to a subgraph."""
        ids = set(self.nodes) if within is None else set(within)
        indeg = {n: 0 for n in ids}
        dependents: Dict[str, List[str]] = {n: [] for n in ids}
        for nid in ids:
            for dep in self.nodes[nid].input_ids:
                if dep in ids:
                    indeg[nid] += 1
                    dependents[dep].append(nid)
        ready = sorted(n for n, d in indeg.items() if d == 0)
        order: List[str] = []
        while ready:
            nid = ready.pop(0)
            order.append(nid)
            for dep in sorted(dependents[nid]):
                indeg[dep] -= 1
                if indeg[dep] == 0:
                    ready.append(dep)
            ready.sort()
        if len(order) != len(ids):
            raise CycleError("dependency cycle detected")
        return order

    def ancestors(self, node_id: str) -> set:
        """node_id plus everything it depends on, transitively."""
        seen = set()
        stack = [node_id]
        while stack:
            nid = stack.pop()
            if nid in seen:
                continue
            seen.add(nid)
            stack.extend(self.nodes[nid].input_ids)
        return seen

    # -- F2: execute with downstream-only failure --------------------------
    def execute(self, runners: Dict[str, Callable], within: Optional[set] = None) -> None:
        """Run nodes in plan order. A runner exception FAILs its node; every
        transitive dependent becomes NOT_READY; unrelated nodes still run."""
        for nid in self.plan(within):
            node = self.nodes[nid]
            upstream = [self.nodes[d] for d in node.input_ids]
            if any(u.status in ("FAILED", "NOT_READY") for u in upstream):
                node.status = "NOT_READY"
                continue
            runner = runners.get(node.op)
            if runner is None:
                node.status, node.error = "FAILED", f"no runner for op {node.op!r}"
                continue
            try:
                node.value = runner(node.params, [u.value for u in upstream])
                node.status = "OK"
            except Exception as e:  # noqa: BLE001 - any runner failure is a node failure
                node.status, node.error = "FAILED", str(e)
