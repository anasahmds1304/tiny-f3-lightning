"""F3 — per-feature releases, independent by construction.

The post's headline change: F3 compiled all features into one merged graph
that was also the release unit, so one bad feature blocked every release.
F3 Lightning compiles each feature into its own configuration, validated,
shipped, and rolled back independently.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

from .graph import Graph


@dataclass
class FeatureVersion:
    version: int
    output_node: str


@dataclass
class Release:
    """Independent per-feature release manager (the Lightning model)."""
    graph: Graph
    runners: Dict[str, Callable]
    active: Dict[str, FeatureVersion] = field(default_factory=dict)
    previous: Dict[str, FeatureVersion] = field(default_factory=dict)
    _next_version: Dict[str, int] = field(default_factory=dict)

    def validate(self, output_node: str, check: Callable[[object], bool]) -> bool:
        """Execute only this feature's subgraph; the check sees its value."""
        sub = self.graph.ancestors(output_node)
        self.graph.execute(self.runners, within=sub)
        node = self.graph.nodes[output_node]
        return node.status == "OK" and bool(check(node.value))

    def ship(self, feature: str, output_node: str, check: Callable[[object], bool]) -> bool:
        """Validate and activate a new version for ONE feature. No other
        feature's active version is touched, pass or fail."""
        if not self.validate(output_node, check):
            return False
        version = self._next_version.get(feature, 1)
        self._next_version[feature] = version + 1
        if feature in self.active:
            self.previous[feature] = self.active[feature]
        self.active[feature] = FeatureVersion(version, output_node)
        return True

    def rollback(self, feature: str) -> FeatureVersion:
        if feature not in self.previous:
            raise ValueError(f"no previous version to roll back for {feature!r}")
        self.active[feature] = self.previous.pop(feature)
        return self.active[feature]


@dataclass
class MergedRelease:
    """The legacy contrast: the whole graph is one release unit. If any
    feature fails validation, NOTHING ships. Exists so the difference is a
    test, not a claim."""
    graph: Graph
    runners: Dict[str, Callable]
    active: Dict[str, FeatureVersion] = field(default_factory=dict)

    def ship_all(self, features: Dict[str, str], checks: Dict[str, Callable]) -> bool:
        self.graph.execute(self.runners)
        for feature, output_node in features.items():
            node = self.graph.nodes[output_node]
            if node.status != "OK" or not checks[feature](node.value):
                return False                    # one bad feature blocks every release
        for feature, output_node in features.items():
            self.active[feature] = FeatureVersion(1, output_node)
        return True
