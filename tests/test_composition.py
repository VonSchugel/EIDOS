"""Independent computational checks of EXP-012. No test presumes an effect sign."""
from collections import Counter
from itertools import product
import json
from math import exp, fsum, isfinite
import unittest

from eidos import study_composition as c
from eidos.worlds import stream


class CompositionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = c.composition(17)
        cls.rows = cls.result["details"]["trials"]

    def test_identical_reexecution_json(self):
        self.assertEqual(c.composition(17), self.result)
        self.assertEqual(json.loads(json.dumps(self.result, allow_nan=False)), self.result)
        self.assertTrue(all(isfinite(x) for x in self.result["metrics"].values()))

    def test_disjoint_generators_and_crossed_design(self):
        report = self.result["details"]["training"]
        self.assertEqual(report["generator"], "permutation")
        self.assertEqual(report["sizes"], [8])
        self.assertEqual(report["lengths"], [2, 3, 4])
        self.assertEqual(report["endpoint_updates"], 288)
        self.assertEqual(report["halt_updates"], 864)
        strata = Counter((r["size"], r["length"], r["family"]) for r in self.rows)
        for key in product((8, 16, 32), (2, 4, 6, 8), ("cycle", "affine")):
            self.assertEqual(strata[key], 6)
        self.assertEqual(len(self.rows), 144)
        self.assertEqual(len(self.result["details"]["cells"]), 12)

    def test_effort_recomputed_from_actual_schedules(self):
        for n in (8, 16, 32):
            rows = [r for r in self.rows if r["size"] == n]
            cost, = [w for w in self.result["details"]["work"] if w["size"] == n]
            for arm in c.ARMS:
                depths = [r["depths"][arm] for r in rows]
                self.assertTrue(all(2 <= k <= 8 for k in depths))
                self.assertEqual(sum(depths), 240)
                self.assertEqual(cost["updates"][arm], sum(depths))
                self.assertEqual(cost["edge_slots"][arm], 3 * n * sum(depths))
            self.assertCountEqual([r["depths"]["adaptive"] for r in rows],
                                  [r["depths"]["shuffled"] for r in rows])
            self.assertTrue(all(r["depths"]["fixed"] == 5 for r in rows))
            self.assertTrue(all(r["depths"]["oracle"] == r["length"] for r in rows))
        self.assertEqual(self.result["metrics"]["step_budget"], 720)
        self.assertEqual(self.result["metrics"]["edge_slots"], 40320)

    def test_endpoint_statistics_from_observed_answers(self):
        m = self.result["metrics"]
        for arm in c.ARMS + ("symbolic",):
            hits = sum(r["answers"][arm] == r["target"] for r in self.rows)
            self.assertEqual(hits / len(self.rows), m[arm])
        self.assertAlmostEqual(m["effect"], m["adaptive"] - m["fixed"])
        for r in self.rows:
            if r["covered"]:
                self.assertEqual(r["answers"]["symbolic"], r["target"])
            self.assertTrue(all(0 <= v < r["size"] for v in r["answers"].values()))

    def test_forward_likelihood_and_gradient_against_enumeration(self):
        obs, truth = c._episode(stream(43, "check"), 8, 4, "permutation", (1, 2, 0), (1,) * 5)
        logits = [[0.2, -0.3, 0.1], [0.0, 0.4, -0.5], [-0.1, -0.2, 0.1]]
        ll, grad = c._likelihood(logits, obs, 4, truth.answer)

        def enumerate_likelihood():
            contributions = []
            for word in product(range(3), repeat=4):
                x = obs.start
                probability = 1.0
                for relation, (glyph, _) in zip(word, obs.tape):
                    x = obs.support[relation][x]
                    row = logits[glyph]
                    probability *= exp(row[relation]) / fsum(exp(v) for v in row)
                if x == truth.answer:
                    contributions.append(probability)
            return fsum(contributions)

        likelihood = enumerate_likelihood()
        self.assertAlmostEqual(exp(ll), likelihood, places=13)
        delta = 1e-5
        for i, j in product(range(3), repeat=2):
            value = logits[i][j]
            logits[i][j] = value + delta
            plus = enumerate_likelihood()
            logits[i][j] = value - delta
            minus = enumerate_likelihood()
            logits[i][j] = value
            self.assertAlmostEqual(grad[i][j], (plus - minus) / (2 * delta * likelihood), places=8)

    def test_probability_mass_and_relabeling(self):
        obs, _ = c._episode(stream(42, "check"), 16, 8, "affine", (2, 1, 0), (1,) * 5)
        mapping = stream(197, "map").sample(range(16), 16)
        transformed = tuple(c._rename(op, mapping) for op in obs.support)
        pointer = c._start(obs)
        mapped = c._start(obs._replace(start=mapping[obs.start]))
        for _ in range(8):
            p = (0.55, 0.35, 0.10)
            pointer = c._advance(pointer, obs.support, p)
            mapped = c._advance(mapped, transformed, p)
            self.assertAlmostEqual(fsum(pointer), 1)
            for i, x in enumerate(pointer):
                self.assertEqual(mapped[mapping[i]], x)

    def test_masks_and_disruption_are_local(self):
        obs, _ = c._episode(stream(43, "check"), 32, 6, "cycle", (2, 1, 0), (1,) * 5)
        self.assertEqual(obs._fields, ("start", "support", "tape"))
        self.assertEqual(len(obs.tape), 8)
        changed = c._rewire(obs, stream(1, "rewrite"))
        for a, b in zip(obs.support, changed.support):
            self.assertEqual(a.count(None), 4)
            self.assertCountEqual(a, b)
            self.assertEqual([v is None for v in a], [v is None for v in b])
        cues = c._disrupt(obs, stream(1, "cue"))
        self.assertCountEqual([v for _, v in cues.tape], [v for _, v in obs.tape])
        self.assertEqual([k for k, _ in cues.tape], [k for k, _ in obs.tape])
        self.assertEqual(cues.support, obs.support)

    def test_streaming_does_not_inspect_future_frames(self):
        obs, _ = c._episode(stream(13, "check"), 8, 4, "cycle", (1, 2, 0), (1,) * 5)
        model = c.Model(((0.5, 0.1, 0.2),) * 3, (1.0,) + (0.0,) * 5)
        # Poison unread frames. Any future access would trigger an invalid index.
        poisoned = obs._replace(tape=obs.tape[:2] + ((99, (1,) * 5),) * 6)
        prediction, depth = c._read(model, poisoned, 2, 8, adaptive=True)
        self.assertEqual(depth, 2)
        self.assertEqual(c._read(model, obs, 2, 8, adaptive=True), (prediction, depth))
        with self.assertRaises(ValueError):
            c._read(model, obs, 1, 9)

    def test_extreme_stop_policies_still_meet_quota(self):
        obs, _ = c._episode(stream(33, "quota"), 8, 2, "cycle", (2, 1, 0), (1,) * 5)
        for sign in (-1.0, 1.0):
            model = c.Model(((0.0,) * 3,) * 3, (sign,) + (0.0,) * 5)
            runs = c._adaptive(model, [obs] * 7)
            self.assertEqual(sum(k for _, k in runs), 35)


if __name__ == "__main__":
    unittest.main()
