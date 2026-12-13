import json
import math
import random
import unittest
from copy import deepcopy
from unittest.mock import patch

from eidos import entities as e
from eidos import evolution as ev


class TestControllers(unittest.TestCase):
    def test_closed_bounds(self):
        for args in [("bad", 2, 8), ("fsm", True, 8), ("table", 0, 1),
                     ("random", 2, 65), ("latent", 0, 8, 0),
                     ("latent", 0, 8, 17), ("random", 2, 4, 3, 1),
                     ("fsm", 1, 4, 2, True, "none")]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                e.make(*args)
        b = e.make("latent", 0, 8)
        for obs, action in [(-1, 2), (0, 3), (8, 1), (True, 0)]:
            with self.assertRaises(ValueError):
                e.predict(b, obs, action)
        with self.assertRaises(ValueError):
            e.learn(b, 0, 1, 2)
        with self.assertRaises(ValueError):
            e.decide(b, 0, 8, random.Random(2))
        with self.assertRaises(ValueError):
            e.predict(dict(b, min_depth=4), 1, 2)

    def test_policy_replay_after_json_sort(self):
        for kind in e.KINDS:
            for policy in e.POLICIES:
                with self.subTest(kind=kind, policy=policy):
                    b = e.make(kind, 11, 5, 7, True, policy)
                    rng = random.Random(19)
                    for i in range(96):
                        copied = json.loads(json.dumps(b, sort_keys=True, allow_nan=False))
                        replay = random.Random()
                        replay.setstate(rng.getstate())
                        obs = i % 5
                        a, pred = e.decide(b, obs, None, rng)
                        self.assertEqual(e.decide(copied, obs, None, replay), (a, pred))
                        self.assertEqual(copied, b)
                        self.assertIn(pred, range(5))
                        self.assertIn(a, range(3))
                        self.assertIn(b["steps"], range(1, 8))
                        e.learn(b, obs, a, rng.randrange(5))
                    self.assertLessEqual(len(b["evidence"]), 3 * 5)

    def test_signal_intervention_is_explicit(self):
        for kind in e.KINDS:
            b = e.make(kind, 10, 8)
            for x in range(8):
                self.assertEqual(e.decide(b, 0, x, random.Random(0))[0], x % 3)
            b["policy"] = "passive"
            self.assertEqual(e.decide(b, 0, 5, random.Random(1))[0], 0)

    def test_fsm_remembers_without_learning(self):
        b = e.make("fsm", 0, 8)
        outputs = [e.predict(b, 0, 0) for _ in range(8)]
        self.assertEqual(outputs, [0, 1, 2, 3] * 2)
        before = deepcopy(b)
        e.learn(b, 0, 0, 1)
        self.assertEqual(before, b)

    def test_table_majority_and_tie(self):
        b = e.make("table", 0, 16)
        self.assertEqual(e.predict(b, 1, 2), 1)
        for label in (12, 3):
            e.learn(b, 1, 2, label)
        self.assertEqual(e.predict(b, 1, 2), 3)
        e.learn(b, 1, 2, 12)
        self.assertEqual(e.predict(b, 1, 2), 12)
        self.assertEqual(e.parameter_count(b), 2)

    def test_information_matches_uniform_bernoulli_integral(self):
        # Uniform prior over Bernoulli parameter p, E[H(p)] = 1/2 nat.
        self.assertAlmostEqual(e.information_gain(2, {}), math.log(2) - 0.5)
        for k in (100, 1000, 4096):
            self.assertLess(e.information_gain(2, {"1": k, "0": k}), 1 / k)

    def test_novelty_and_information_probe_unvisited_pairs(self):
        for policy in ("novelty", "information"):
            b = e.make("table", 1, 8, policy=policy)
            actions = []
            for i in range(3):
                a, _ = e.decide(b, 1, None, random.Random(i))
                actions.append(a)
                e.learn(b, 1, a, 2)
            self.assertEqual(set(actions), {0, 1, 2})

    def test_progress_reacts_to_a_falling_error_rate(self):
        b = e.make("table", 10, 8, policy="progress")
        for a in range(3):
            e.predict(b, 0, a)
            e.learn(b, 0, a, 0 if a == 1 else 1)
        self.assertEqual(e.decide(b, 0, None, random.Random(0))[0], 1)

    def test_codewords_are_distinct_and_immutable(self):
        for n in range(2, 65):
            codes = e.codebook(n)
            self.assertEqual(len(set(codes)), n)
            self.assertTrue(all(len(v) in (8, 16) for v in codes))
            with self.assertRaises(TypeError):
                codes[0][0] = 1

    def test_fixed_and_adaptive_depth(self):
        b = e.make("latent", 5, 16, depth=8)
        lengths = set()
        for x in range(16):
            e.predict(b, x, 2)
            lengths.add(b["steps"])
            self.assertEqual(len(b["trajectory"]), b["steps"])
            self.assertEqual(b["trajectory"][-1], b["latent"])
        self.assertGreater(len(lengths), 1)
        b.update(adaptive=False, depth=16)
        e.predict(b, 1, 1)
        self.assertEqual(b["steps"], 16)
        b.update(adaptive=True, min_depth=12)
        e.predict(b, 1, 1)
        self.assertGreaterEqual(b["steps"], 12)
        self.assertEqual(e.parameter_count(b), 3 * 16**2 + 16)

    def test_latent_gradient_by_central_differences(self):
        b = e.make("latent", 31, 8, depth=5, adaptive=False)
        e.predict(b, 2, 0)
        old = deepcopy(b)
        e.predict(b, 3, 1)
        e.learn(b, 3, 1, 4)

        def loss(candidate):
            e.predict(candidate, 3, 1)
            return sum((y - v)**2 for y, v in
                       zip(e.codebook(8)[4], candidate["forecast"])) / 16

        for param in (lambda b: b["gain"], lambda b: b["weights"][1][3]):
            for j in (0, 3, 7):
                left, right = deepcopy(old), deepcopy(old)
                param(left)[j] -= 1e-6
                param(right)[j] += 1e-6
                grad = (loss(right) - loss(left)) / 2e-6
                actual = (param(old)[j] - param(b)[j]) / old["genome"]["rate"]
                self.assertAlmostEqual(actual, grad, places=7)
        self.assertEqual(b["weights"][0], old["weights"][0])

    def test_latent_fits_repeated_cyclic_transitions(self):
        b = e.make("latent", 12, 8)
        rows = [(x, a, (x + a + 1) % 8) for x in range(8) for a in range(3)]
        hits = []
        rng = random.Random(12)
        for _ in range(16):
            rng.shuffle(rows)
            correct = 0
            for x, a, y in rows:
                correct += int(e.predict(b, x, a) == y)
                e.learn(b, x, a, y)
            hits.append(correct)
        self.assertGreater(hits[-1], hits[0])
        self.assertGreaterEqual(hits[-1], 21)
        self.assertTrue(all(0.65 <= g <= 1.35 for g in b["gain"]))

    def test_teaching_is_detached_and_compatible(self):
        for kind in ("table", "latent"):
            teacher = e.make(kind, 7, 8)
            e.predict(teacher, 1, 2)
            e.learn(teacher, 1, 2, 0)
            pupil = e.clone_genome(teacher, 0)
            self.assertFalse(pupil["memory"])
            self.assertFalse(pupil["evidence"])
            self.assertTrue(e.teach(teacher, pupil))
            self.assertFalse(pupil["trajectory"])
            original = deepcopy(teacher)
            e.predict(pupil, 1, 2)
            e.learn(pupil, 1, 2, 7)
            self.assertEqual(teacher, original)
            self.assertFalse(e.teach(teacher, e.make(kind, 0, 7)))
            self.assertFalse(e.teach(teacher, e.make("fsm", 0, 8)))
        self.assertFalse(e.teach(e.make("random", 0, 8), e.make("random", 1, 8)))

    def test_trusted_extension_hooks(self):
        class Increment(e.Architecture):
            def forecast(self, brain, obs, action):
                return (obs + action) % brain["n"]

        with patch.dict(e.ARCHITECTURES, increment=Increment()):
            b = e.make("increment", 0, 8)
            self.assertEqual(e.predict(b, 7, 2), 1)
        with patch.dict(e.OBJECTIVES, frozen=lambda target, forecast: 0.0):
            b = e.make("latent", 2, 8)
            b["objective"] = "frozen"
            e.predict(b, 7, 2)
            old = deepcopy(b)
            e.learn(b, 7, 2, 0)
            self.assertEqual(b, old)


def cohort(n=6):
    return [dict(id=f"W:{i}", world="W", age=10, correct=i, counts=[10, 0, 0],
                 brain=e.make("table", i, 8), obs=i % 8, energy=8+i, parent=None,
                 generation=0, signal=None, action=0, prediction=0) for i in range(n)]


class TestEvolution(unittest.TestCase):
    def test_objective_elites_keep_resources_and_lineages(self):
        pop = cohort(7)
        expected = [(p["energy"], p["obs"]) for p in pop]
        events = ev.evolve(pop, "objective", random.Random(17), 8)
        self.assertEqual(len(events), 6)
        self.assertEqual(expected, [(p["energy"], p["obs"]) for p in pop])
        self.assertEqual([p["id"] for p in pop[3:]], ["W:3", "W:4", "W:5", "W:6"])
        for event in events[1::2]:
            self.assertEqual(event["type"], "birth")
            self.assertNotEqual(event["parent"], event["partner"])
            self.assertFalse(event["inherited"])
            self.assertEqual(event["generation"], 1)
        self.assertTrue(all(p["age"] == 0 for p in pop[:3]))

    def test_low_quality_outlier_survives_diversity_pressure(self):
        for mode in ("novelty", "quality_diversity"):
            pop = cohort()
            pop[0]["counts"] = [0, 0, 10]
            ev.evolve(pop, mode, random.Random(9), 8)
            self.assertEqual(pop[0]["id"], "W:0")

    def test_transfer_policy_and_bounded_mutations(self):
        changed = set()
        for seed in range(32):
            pop = cohort(2)
            e.learn(pop[1]["brain"], 0, 1, 7)
            trial = deepcopy(pop)
            ev.evolve(pop, "objective", random.Random(seed), 8, inherit=False)
            birth = ev.evolve(trial, "objective", random.Random(seed), 8, inherit=True)[1]
            changed.add(birth["mutation"])
            self.assertFalse(pop[0]["brain"]["evidence"])
            self.assertEqual(bool(trial[0]["brain"]["evidence"]), birth["inherited"])
            self.assertEqual(birth["inherited"], birth["kind"] == "table")
            self.assertEqual(pop[0]["brain"]["genome"], trial[0]["brain"]["genome"])
            self.assertIn(birth["genome"]["depth"], range(1, 17))
        self.assertEqual(changed, {"kind", "depth", "adaptive", "policy"})

    def test_long_replay_unique_ids_and_population_bound(self):
        for mode in ev.SELECTORS:
            pop = cohort(8)
            seen = {item["id"] for item in pop}
            rng = random.Random(8)
            for tick in range(1, 65):
                before = json.loads(json.dumps(pop, sort_keys=True))
                replay = random.Random()
                replay.setstate(rng.getstate())
                events = ev.evolve(pop, mode, rng, tick, True)
                self.assertEqual(events, ev.evolve(before, mode, replay, tick, True))
                self.assertEqual(pop, before)
                self.assertEqual(len(pop), 8)
                for birth in events[1::2]:
                    self.assertNotIn(birth["actor"], seen)
                    self.assertIn(birth["parent"], seen)
                    seen.add(birth["actor"])

    def test_invalid_selector_and_no_selection(self):
        pop = cohort(4)
        rng = random.Random(3)
        self.assertEqual(ev.evolve(pop, "off", rng, 1), [])
        self.assertEqual(ev.evolve(pop[:1], "objective", rng, 1), [])
        with patch.dict(ev.SELECTORS, bad=lambda *args: [1, 1]):
            with self.assertRaises(ValueError):
                ev.evolve(pop, "bad", rng, 1)


if __name__ == "__main__":
    unittest.main()
