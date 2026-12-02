# Spec — tiny version of the F3 Lightning mechanisms

Source post: "F3 Lightning: How Meta Accelerates Ads ML Features to Production at Scale" — https://engineering.fb.com/2026/11/03/ml-applications/f3-lightning-how-meta-accelerates-ads-ml-features-to-production/ (Meta Engineering, Nov 3 2026, by Xiaohe Dong, Jonathan He, Jesus Francisco Anaya Gonzalez, Purbesh Sahoo, Daniel Wang).

Process: spec first (from the post), held-out tests from the spec, implementation last; first-run results unedited in RESULTS.md. Stdlib only; Meta's fleet becomes a few hundred lines, the invariants stay.

The post's problem: F3 compiled every feature into one merged graph that was also the release unit, so one bad feature blocked every release. F3 Lightning gives each feature its own compiled configuration — validated, shipped, and rolled back independently — while still sharing computation through stable identifiers and one topological execution plan where a failed node marks only its downstream as not ready.

## F1 — Stable computation identity + sharing (`ids.py`, `graph.py`)

- A computation is `(op, params, input_ids)`. Its id is a deterministic hash of exactly those three things (params canonicalized, inputs order-preserved — argument order matters).
- Registering the same logical computation twice (even from different features) yields the **same node, once**: the graph's node count does not grow, and both features point at the shared node.
- Different params or different inputs → different id.

## F2 — One topological plan, downstream-only failure (`graph.py`)

- `plan()` returns every node in topological order (inputs before dependents); a dependency cycle raises `CycleError`.
- `execute(runners)` runs nodes in plan order. Statuses: `OK`, `FAILED` (the node's runner raised; error kept), `NOT_READY` (some upstream failed; never ran).
- **A failed node marks only its downstream nodes as not ready.** Nodes not downstream of any failure run normally. A feature's value is available iff its output node is `OK`.

## F3 — Per-feature releases, independent by construction (`release.py`)

- Each feature releases on its own: `validate(feature)` executes only that feature's subgraph (its output node's ancestors) against the registered runners and check functions; a validation failure rejects **that feature's release only**.
- `ship(feature)` activates a new version for that feature; other features' active versions are untouched — before and after states of every other feature are equal.
- `rollback(feature)` restores that feature's previous version; a feature with no prior version cannot be rolled back (error).
- The legacy contrast, as a scenario: a `MergedRelease` helper that ships all-or-nothing (the old F3 behavior) blocks every feature when one fails validation, while `Release` ships the good ones — same inputs, opposite outcome.

## F4 — Priority release queue (`queue.py`)

- Releases queue with `(impact, risk)`. Ordering: higher impact first; equal impact → lower risk first; still equal → FIFO. Deterministic.
- `pop()` yields in that order; a rejected (failed-validation) release is reported and does not stop later releases from being processed.

## Held-out scenario rules
Assertions on observable results only. The two signature invariants each get a scenario: (a) identical computations from different features share one node; (b) one bad feature's failure leaves every other feature's release and execution untouched — the exact sentence the post leads with.
