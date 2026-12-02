"""F4 — priority release queue.

The post: releases go through a priority queue ordered by impact and risk.
Higher impact first; equal impact, lower risk first; still equal, FIFO.
"""
from __future__ import annotations

import heapq
import itertools
from dataclasses import dataclass, field
from typing import List, Optional, Tuple


@dataclass(frozen=True)
class QueuedRelease:
    feature: str
    impact: float
    risk: float


@dataclass
class ReleaseQueue:
    _heap: List[Tuple[float, float, int, QueuedRelease]] = field(default_factory=list)
    _counter: itertools.count = field(default_factory=itertools.count)

    def push(self, feature: str, impact: float, risk: float) -> None:
        item = QueuedRelease(feature, impact, risk)
        heapq.heappush(self._heap, (-impact, risk, next(self._counter), item))

    def pop(self) -> Optional[QueuedRelease]:
        if not self._heap:
            return None
        return heapq.heappop(self._heap)[3]

    def __len__(self) -> int:
        return len(self._heap)
