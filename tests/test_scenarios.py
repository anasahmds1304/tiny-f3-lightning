"""Held-out scenarios for tiny-f3-lightning, written from SPEC.md before the
implementation ran. Run: python -m unittest discover -s tests
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tinyf3 import (  # noqa: E402
    CycleError, Graph, MergedRelease, Release, ReleaseQueue, computation_id,
)

RUNNERS = {
    "const": lambda params, inputs: params["value"],
    "add": lambda params, inputs: sum(inputs),
    "mul": lambda params, inputs: inputs[0] * inputs[1],
    "boom": lambda params, inputs: (_ for _ in ()).throw(RuntimeError("boom")),
}


# ---------------------------------------------------------- F1: stable identity
class IdentityScenarios(unittest.TestCase):
    def test_same_computation_from_two_features_shares_one_node(self):
        g = Graph()
        a = g.register("const", {"value": 2})
        # two features both need add(a, a) with the same params
        n1 = g.register("add", {}, [a, a])
        n2 = g.register("add", {}, [a, a])
        self.assertEqual(n1, n2)
        self.assertEqual(len(g.nodes), 2)       # const + one shared add

    def test_different_params_or_inputs_get_different_ids(self):
        self.assertNotEqual(computation_id("op", {"k": 1}, ["a"]),
                            computation_id("op", {"k": 2}, ["a"]))
        self.assertNotEqual(computation_id("op", {"k": 1}, ["a"]),
                            computation_id("op", {"k": 1}, ["b"]))

    def test_input_order_matters(self):
        self.assertNotEqual(computation_id("sub", {}, ["a", "b"]),
                            computation_id("sub", {}, ["b", "a"]))

    def test_id_is_deterministic_across_param_insertion_order(self):
        self.assertEqual(computation_id("op", {"a": 1, "b": 2}, []),
                         computation_id("op", {"b": 2, "a": 1}, []))

    def test_registering_with_unknown_input_raises(self):
        with self.assertRaises(KeyError):
            Graph().register("add", {}, ["ghost"])


# ---------------------------------------------------------- F2: plan + failure
class ExecutionScenarios(unittest.TestCase):
    def build(self):
        g = Graph()
        a = g.register("const", {"value": 2})
        b = g.register("boom", {})                 # will fail
        ok = g.register("add", {}, [a, a])         # independent of b
        downstream = g.register("add", {}, [b, a]) # depends on the failure
        deeper = g.register("add", {}, [downstream, a])
        return g, a, b, ok, downstream, deeper

    def test_topological_plan_puts_inputs_first(self):
        g, a, b, ok, downstream, deeper = self.build()
        order = g.plan()
        self.assertLess(order.index(a), order.index(ok))
        self.assertLess(order.index(b), order.index(downstream))
        self.assertLess(order.index(downstream), order.index(deeper))

    def test_cycle_raises(self):
        g = Graph()
        a = g.register("const", {"value": 1})
        n = g.register("add", {}, [a])
        g.nodes[a].input_ids = [n]                 # force a cycle
        with self.assertRaises(CycleError):
            g.plan()

    def test_failure_poisons_only_downstream(self):
        g, a, b, ok, downstream, deeper = self.build()
        g.execute(RUNNERS)
        self.assertEqual(g.nodes[b].status, "FAILED")
        self.assertEqual(g.nodes[downstream].status, "NOT_READY")
        self.assertEqual(g.nodes[deeper].status, "NOT_READY")
        self.assertEqual(g.nodes[ok].status, "OK")     # untouched branch ran
        self.assertEqual(g.nodes[ok].value, 4)

    def test_missing_runner_fails_node_not_process(self):
        g = Graph()
        n = g.register("mystery", {})
        g.execute(RUNNERS)
        self.assertEqual(g.nodes[n].status, "FAILED")
        self.assertIn("no runner", g.nodes[n].error)


# ---------------------------------------------------------- F3: releases
class ReleaseScenarios(unittest.TestCase):
    def build(self):
        g = Graph()
        a = g.register("const", {"value": 3})
        good = g.register("add", {}, [a, a])       # feature "good" -> 6
        bad = g.register("boom", {})               # feature "bad" fails
        return g, good, bad

    def test_bad_feature_release_rejected_good_one_ships(self):
        g, good, bad = self.build()
        rel = Release(g, RUNNERS)
        self.assertFalse(rel.ship("bad", bad, check=lambda v: True))
        self.assertTrue(rel.ship("good", good, check=lambda v: v == 6))
        self.assertIn("good", rel.active)
        self.assertNotIn("bad", rel.active)

    def test_shipping_one_feature_leaves_others_untouched(self):
        g, good, bad = self.build()
        other = g.register("const", {"value": 9})
        rel = Release(g, RUNNERS)
        self.assertTrue(rel.ship("other", other, check=lambda v: v == 9))
        before = rel.active["other"]
        self.assertTrue(rel.ship("good", good, check=lambda v: v == 6))
        self.assertIs(rel.active["other"], before)

    def test_validation_check_can_reject_a_running_feature(self):
        g, good, bad = self.build()
        rel = Release(g, RUNNERS)
        self.assertFalse(rel.ship("good", good, check=lambda v: v == 999))

    def test_rollback_restores_previous_version_only_for_that_feature(self):
        g, good, bad = self.build()
        rel = Release(g, RUNNERS)
        rel.ship("good", good, check=lambda v: True)
        rel.ship("good", good, check=lambda v: True)       # v2
        self.assertEqual(rel.active["good"].version, 2)
        restored = rel.rollback("good")
        self.assertEqual(restored.version, 1)

    def test_rollback_without_history_raises(self):
        g, good, bad = self.build()
        rel = Release(g, RUNNERS)
        with self.assertRaises(ValueError):
            rel.rollback("never-shipped")

    def test_legacy_merged_release_blocks_everything_lightning_does_not(self):
        """The post's headline, as a test: same graph, same checks — the merged
        unit ships nothing because one feature is bad; per-feature ships the good."""
        g1, good1, bad1 = self.build()
        merged = MergedRelease(g1, RUNNERS)
        shipped = merged.ship_all({"good": good1, "bad": bad1},
                                  {"good": lambda v: v == 6, "bad": lambda v: True})
        self.assertFalse(shipped)
        self.assertEqual(merged.active, {})                # old world: all blocked

        g2, good2, bad2 = self.build()
        rel = Release(g2, RUNNERS)
        rel.ship("bad", bad2, check=lambda v: True)
        rel.ship("good", good2, check=lambda v: v == 6)
        self.assertEqual(list(rel.active), ["good"])       # new world: good ships


# ---------------------------------------------------------- F4: priority queue
class QueueScenarios(unittest.TestCase):
    def test_impact_desc_then_risk_asc_then_fifo(self):
        q = ReleaseQueue()
        q.push("low-impact", impact=1, risk=0)
        q.push("high-risky", impact=5, risk=9)
        q.push("high-safe", impact=5, risk=1)
        q.push("high-safe-later", impact=5, risk=1)
        order = [q.pop().feature for _ in range(4)]
        self.assertEqual(order, ["high-safe", "high-safe-later", "high-risky", "low-impact"])

    def test_pop_empty_returns_none(self):
        self.assertIsNone(ReleaseQueue().pop())

    def test_rejected_release_does_not_block_later_ones(self):
        g = Graph()
        a = g.register("const", {"value": 3})
        good = g.register("add", {}, [a, a])
        bad = g.register("boom", {})
        rel = Release(g, RUNNERS)
        q = ReleaseQueue()
        q.push("bad", impact=9, risk=0)
        q.push("good", impact=1, risk=0)
        outcomes = {}
        while (item := q.pop()) is not None:
            node = {"bad": bad, "good": good}[item.feature]
            outcomes[item.feature] = rel.ship(item.feature, node, check=lambda v: True)
        self.assertEqual(outcomes, {"bad": False, "good": True})


if __name__ == "__main__":
    unittest.main()
