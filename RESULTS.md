# Scenario results

Process: SPEC.md first (from the post), tests from the spec, implementation last, then this run. Unedited.

## First run — 2026-12-03, Python 3.13, Windows 11

```
Ran 18 tests in 0.002s

OK
```

**18 passed, 0 failed.**

| Mechanism | Scenarios | Result |
|---|---|---|
| F1 Stable computation identity + sharing | 5 | pass |
| F2 Topological plan + downstream-only failure | 4 | pass |
| F3 Per-feature releases (incl. the merged-release contrast) | 6 | pass |
| F4 Priority release queue | 3 | pass |

The scenario that earns its keep: `test_legacy_merged_release_blocks_everything_lightning_does_not` — the same graph and the same checks run through both release models; the merged unit ships nothing because one feature is bad, the per-feature model ships the good one. That is the post's headline, held as an executable fact.
