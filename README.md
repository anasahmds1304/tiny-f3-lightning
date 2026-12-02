# tiny-f3-lightning

Tiny, stdlib-Python models of the mechanisms in Meta's ["F3 Lightning: How Meta Accelerates Ads ML Features to Production at Scale"](https://engineering.fb.com/2026/11/03/ml-applications/f3-lightning-how-meta-accelerates-ads-ml-features-to-production/) (Meta Engineering, Nov 3 2026, by Xiaohe Dong, Jonathan He, Jesus Francisco Anaya Gonzalez, Purbesh Sahoo and Daniel Wang) — with the post's headline claim as a test.

**Built with AI coding agents (Claude Code), disclosed up front.** Workflow: [SPEC.md](SPEC.md) written first from the post, held-out scenarios in [tests/](tests/) from the spec, implementation last. First-run results unedited in [RESULTS.md](RESULTS.md). I'm Anas — I build workflow automations and test them against scenarios the build never saw. Other samples: [n8n-lead-workflows](https://github.com/anasahmds1304/n8n-lead-workflows) (141 held-out cases, failures published), [tiny-effective-agents](https://github.com/anasahmds1304/tiny-effective-agents), [tiny-conductor](https://github.com/anasahmds1304/tiny-conductor).

**Scope honesty:** Meta's point is doing this across thousands of production models; mine is that the *invariants* fit in a few hundred lines. Fleet-scale becomes 18 scenarios.

## The mechanisms

| Post mechanism | File | The invariant the tiny version keeps |
|---|---|---|
| Stable computation identity | [`tinyf3/graph.py`](tinyf3/graph.py) | id = hash(op, canonicalized params, ordered input ids). The same logical computation registered from two features merges into **one shared node**; input order and params changes produce new identities. |
| One topological plan, downstream-only failure | [`tinyf3/graph.py`](tinyf3/graph.py) | inputs before dependents, cycles raise; a failed node marks **only its downstream** `NOT_READY` — unrelated branches still run and keep their values. |
| Per-feature releases | [`tinyf3/release.py`](tinyf3/release.py) | each feature validates on its own subgraph, ships and rolls back alone. The repo also keeps a `MergedRelease` model of the *old* F3 (whole graph = one release unit), so the post's headline — "one bad feature blocked every release" — is a passing test contrasting the two worlds, not a claim. |
| Priority release queue | [`tinyf3/queue.py`](tinyf3/queue.py) | impact desc, then risk asc, then FIFO; a rejected release never blocks the ones behind it. |

## Run it

```bash
python -m unittest discover -s tests -v
```

No dependencies. 18 held-out scenarios; the two signature ones are `test_failure_poisons_only_downstream` and `test_legacy_merged_release_blocks_everything_lightning_does_not`.

## Results

First run: **18/18 passed** — recorded unedited in [RESULTS.md](RESULTS.md). Failures, when they happen, get published (my n8n repo pins an open defect at the top of its results).

## License

MIT
