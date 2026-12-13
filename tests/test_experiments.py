"""Check design invariants independently of whether any hypothesis wins."""
import json
from math import isfinite
from statistics import mean
import unittest

from eidos.experiments import run, TITLES
from eidos.study_learning import _posterior, _rename, _word
from eidos.study_social import (_exploit, _install, _parity_accuracy, _path,
                                _payoff, _team_guess)


class ProtocolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = {code: run(code, 17) for code in TITLES}

    def test_all_reexecute_and_round_trip(self):
        self.assertEqual(set(TITLES), {f"EXP-{n:03}" for n in range(1, 14)})
        for code, result in self.results.items():
            with self.subTest(code=code):
                self.assertEqual(result, run(code, 17))
                self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
                self.assertIn("effect", result["metrics"])
                self.assertTrue(all(isfinite(v) for v in result["metrics"].values()))
                for key in ("description", "caveat", "details", "version"):
                    self.assertTrue(result[key])

    def test_reject_noncanonical_inputs(self):
        for seed in (-1, 0.5, True, 2**31, "17", None):
            with self.assertRaises(ValueError):
                run("EXP-001", seed)
        for code in ("exp-001", 1, [], "EXP-014", "__import__"):
            with self.assertRaises(ValueError):
                run(code, 1)

    def test_conjugate_composition_and_support(self):
        r = self.results["EXP-001"]
        d = r["details"]
        self.assertFalse(set(d["held_out"]) & set(d["support"]))
        self.assertEqual(len(d["held_out"]), 8)
        self.assertGreaterEqual(r["metrics"]["clean_isomorphic_size"], 5)
        primitive, p = d["primitives"], d["relabeling"]
        iso = [_rename(op, p) for op in primitive]
        for x in d["held_out"]:
            self.assertEqual(p[_word(primitive, d["hidden_word"], x)],
                             _word(iso, d["hidden_word"], p[x]))
        self.assertEqual(r["metrics"]["symbolic_held_out"], r["metrics"]["symbolic_isomorphic"])

    def test_exact_depth_budgets(self):
        result = self.results["EXP-002"]
        for row in result["details"]:
            n = row["size"]
            steps = row["adaptive_schedule"]
            self.assertEqual(sum(steps), 9 * n)
            self.assertEqual(len(steps), 3 * n)
            self.assertTrue(all(1 <= k <= 6 for k in steps))
            self.assertCountEqual(steps, row["shuffled_schedule"])
            self.assertEqual(row["fixed_steps"], sum(steps))
            self.assertEqual(row["trainable"], 3 * 8 * 8 + 8)
            self.assertEqual(len({(x, a) for x, a, y in row["test_order"]}), 3 * n)
        self.assertEqual(result["metrics"]["step_budget"], 162)

    def test_replacements_and_effort(self):
        r = self.results["EXP-003"]
        for arm, detail in r["details"].items():
            self.assertEqual(len(detail["births"]), 0 if arm == "off" else 12)
            ids = [b["actor"] for b in detail["births"]]
            self.assertEqual(len(ids), len(set(ids)))
            for w in detail["windows"]:
                self.assertLessEqual(w["correct"], w["active"])
                self.assertEqual(sum(w["kinds"].values()), 6)
                self.assertTrue(0 <= w["panel"] <= 1)
            self.assertLess(r["metrics"][arm + "_activity"], 1)

    def test_signal_intervention(self):
        r = self.results["EXP-004"]
        test = r["details"]["test"]
        self.assertEqual(r["metrics"]["shuffled"], 0.25)
        self.assertEqual(r["metrics"]["live"], mean(e["response"] == e["cue"] for e in test))
        self.assertEqual(r["metrics"]["listening"],
                         mean(e["response"] != f["response"] for e in test for f in test))

    def test_alignment_is_positive_control(self):
        r = self.results["EXP-005"]
        self.assertCountEqual(r["details"]["inferred_adapter"], range(13))
        self.assertEqual(r["metrics"]["aligned_zero_shot"], 1)
        self.assertEqual(r["metrics"]["cold_final"], 1)
        self.assertEqual(r["metrics"]["aligned_auc"], 1)

    def test_only_permitted_signals_change_actions(self):
        trace = self.results["EXP-006"]["details"]
        self.assertEqual(len(trace["coupled"]), 32)
        for isolated, coupled, partial in zip(trace["isolated"], trace["coupled"], trace["partial"]):
            self.assertEqual(isolated["source"], coupled["source"])
            self.assertEqual(isolated["source"], partial["source"])
            self.assertTrue(all(e["type"] != "information" for e in isolated["events"]))
            self.assertEqual(coupled["actions"], [coupled["source"] % 3] * 3)
            events = [e for e in partial["events"] if e["type"] == "information"]
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]["applied"], partial["source"] % 2 == 0)

    def test_antisymmetric_payoff_and_exploitability(self):
        a, b, c = [(i,) * 4 for i in range(3)]
        self.assertEqual(_payoff(a, b), -_payoff(b, a))
        self.assertEqual(_exploit([a, b, c]), 0)
        self.assertEqual(_exploit([a]), 1)
        for row in self.results["EXP-007"]["details"]["coupled"]:
            self.assertTrue(0 <= row["turnover"] <= 1)
            self.assertAlmostEqual(sum(row["a_context_zero"]), 1)
            self.assertAlmostEqual(sum(row["b_context_zero"]), 1)

    def test_coverage_contributes_information(self):
        self.assertEqual(_team_guess([0, 0, 1], [1, 0, 1], 1), 1)
        self.assertEqual(_team_guess([0, 1, 2], [1, 0, 1], 1), 0)
        self.assertEqual(_parity_accuracy((0, 1, 2)), 1)
        self.assertEqual(_parity_accuracy((0, 0, 2)), 0.5)
        m = self.results["EXP-008"]["metrics"]
        self.assertEqual(m["isolated_accuracy"], 0.5)
        self.assertAlmostEqual(m["stable_accuracy"], 0.5 + m["stable_coverage"] / 2)

    def test_detection_and_known_noise(self):
        m = self.results["EXP-009"]["metrics"]
        self.assertEqual(m["stationary_false_alarms"], 0)
        self.assertEqual(m["coverage_passive"], 0.5)
        self.assertEqual(m["noise_passive"], 0)
        self.assertGreater(_posterior([])[1], 0)
        self.assertEqual(_posterior([0, 1]), ([0.25] * 4, 0))
        self.assertLess(_posterior([2] * 8)[1], _posterior([2])[1])

    def test_structure_certificates_and_erasure(self):
        graph = [[1], [2], [3], [0]]
        macros = {}
        for malformed in ([1, 2], [0, 3, 2], [0, 1, -1], [False, 1, 2], [0, 1, 0]):
            with self.assertRaises(ValueError):
                _install(graph, macros, malformed)
        self.assertFalse(macros)
        _install(graph, macros, [0, 1, 2, 3])
        self.assertEqual(_path(graph, macros, 0, 3), [0, 3])
        self.assertEqual(_path(graph, {}, 0, 3), [0, 1, 2, 3])
        r = self.results["EXP-010"]
        checked = {}
        for event in r["details"]["events"]:
            _install(r["details"]["graph"], checked, event["witness"])
        self.assertEqual(len(checked), r["metrics"]["structures"])
        self.assertGreaterEqual(r["metrics"]["effect"], 0)


if __name__ == "__main__":
    unittest.main()
