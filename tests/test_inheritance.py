"""EXP-013 checks concern identification and reproducibility, independent of the sign."""

import json
import unittest
from collections import Counter
from copy import deepcopy
from math import fsum, isfinite
from unittest.mock import patch

from eidos import entities
from eidos.study_inheritance import _design, _panel, inheritance


class InheritanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.example = inheritance(37)
        cls.metrics = cls.example["metrics"]
        cls.data = cls.example["details"]
        cls.arms = {(a["regime"], a["selector"], a["inherit"]): a
                    for a in cls.data["arms"]}

    def test_deterministic_and_serializable(self):
        self.assertEqual(self.example, inheritance(37))
        self.assertEqual(self.example, json.loads(json.dumps(self.example, allow_nan=False)))
        self.assertTrue(all(type(v) in (float, int) and isfinite(v)
                            for v in self.metrics.values()))
        self.assertNotEqual(_design(37), _design(38))

    def test_exhaustive_partition_and_law_shift(self):
        possible = {(x, a) for x in range(8) for a in range(3)}
        for seed in (0, 1, 37, 731, 2**31 - 1):
            design = _design(seed)
            withheld = {tuple(q) for q in design["held_out_queries"]}
            self.assertEqual(Counter(a for x, a in withheld), {0: 2, 1: 2, 2: 2})
            for tape in design["tapes"]:
                self.assertEqual(len(tape), 18)
                self.assertEqual({tuple(q) for q in tape}, possible - withheld)
            self.assertCountEqual(design["labels"], range(8))
            shifts = design["offsets"]
            differences = {(b - a) % 8 for a, b in zip(shifts["stationary"], shifts["shifted"])}
            self.assertEqual(len(differences), 1)
            self.assertNotIn(0, differences)

    def test_learning_never_receives_test_pairs(self):
        seen = Counter()
        learn = entities.learn

        def observe(brain, x, a, target):
            seen[x, a] += 1
            learn(brain, x, a, target)

        with patch.object(entities, "learn", observe):
            result = inheritance(12)
        withheld = {tuple(q) for q in result["details"]["held_out_queries"]}
        self.assertFalse(withheld & set(seen))
        self.assertEqual(len(seen), 18)
        # Seven main prefixes + one immediate-copy control, each 3 shared then 2 forks.
        self.assertEqual(set(seen.values()), {8 * (3 + 2) * 8})

    def test_age_exposure_and_fixed_cohort(self):
        self.assertEqual(len(self.arms), 14)
        first = self.data["arms"][0]["history"][0]
        for arm in self.data["arms"] + self.data["last_copy"]:
            learning = arm["selector"] == "learning"
            self.assertEqual(arm["history"][0], first)
            self.assertEqual(arm["actions"], 8 * 18 * 4)
            self.assertGreaterEqual(arm["steps"], arm["actions"])
            self.assertEqual(arm["age"], 72 if learning else 18)
            self.assertEqual(len(arm["births"]), 0 if learning else 24)
            for g, window in enumerate(arm["history"]):
                self.assertEqual(sum(window["kinds"].values()), 8)
                self.assertEqual(len(window["residents"]), 8)
                for r in window["residents"]:
                    passes = (g + 1) if learning else 1
                    self.assertEqual(r["age"], 18 * passes)
                    self.assertEqual(r["counts"], [6 * passes] * 3)
            shares = arm["history"][-1]["kinds"].values()
            self.assertEqual(arm["diversity"], 1 - fsum((c / 8)**2 for c in shares))

    def test_same_prefix_and_lineage_links(self):
        for (regime, selector, inherit), arm in self.arms.items():
            if regime == "shifted":
                continue
            shifted = self.arms["shifted", selector, inherit]
            self.assertEqual(arm["births"], shifted["births"])
            self.assertEqual(arm["history"][:3], shifted["history"][:3])
            self.assertEqual(arm["diversity"], shifted["diversity"])
            kinds = {p["id"]: p["kind"] for p in self.data["founders"]}
            for birth in arm["births"]:
                self.assertNotEqual(birth["parent"], birth["partner"])
                self.assertIn(birth["parent"], kinds)
                self.assertIn(birth["partner"], kinds)
                self.assertNotIn(birth["actor"], kinds)
                kinds[birth["actor"]] = birth["kind"]
                compatible = kinds[birth["parent"]] == birth["kind"] in {"latent", "table"}
                self.assertEqual(birth["inherited"], inherit and compatible)
            self.assertEqual(arm["transfers"], sum(b["inherited"] for b in arm["births"]))
            if selector != "learning":
                for gen in (1, 2, 3):
                    cohort = [b for b in arm["births"] if b["generation"] == gen]
                    for field in ("parent", "partner"):
                        self.assertCountEqual(Counter(b[field] for b in cohort).values(),
                                              [2, 2, 2, 2])

    def test_neutral_and_last_copy_comparisons_hold_ancestry_fixed(self):
        for match in self.data["last_copy"]:
            r = match["regime"]
            fresh = self.arms[r, "objective", False]
            self.assertEqual(match["history"][:3], fresh["history"][:3])
            self.assertEqual(match["diversity"], fresh["diversity"])
            self.assertEqual(match["steps"] >= match["actions"], True)
            self.assertTrue(all(b["generation"] == 3 or not b["inherited"]
                                for b in match["births"]))
            for original, copied in [(fresh, match), (self.arms[r, "random", False],
                                                       self.arms[r, "random", True])]:
                self.assertEqual(original["births"],
                                 [dict(b, inherited=False) for b in copied["births"]])
            self.assertEqual(self.metrics[r + "_last_copy_held_out"],
                             match["held_out"] - fresh["held_out"])

    def test_audit_scores_and_all_primary_contrasts(self):
        for arm in self.data["arms"] + self.data["last_copy"]:
            labels = self.data["labels"]
            offsets = self.data["offsets"][arm["regime"]]
            targets = [labels[(labels.index(x) + offsets[a]) % 8]
                       for x, a in self.data["held_out_queries"]]
            self.assertEqual(targets, arm["held_out_targets"])
            hits = sum(pred == y for row in arm["held_out_predictions"]
                       for pred, y in zip(row, targets))
            self.assertEqual(arm["held_out"], hits / 48)
        self.assertEqual(self.metrics["effect"], self.arms["shifted", "objective", True]["held_out"]
                         - self.arms["shifted", "objective", False]["held_out"])
        for regime in ("stationary", "shifted"):
            for inherit in (True, False):
                suffix = "_on" if inherit else "_off"
                for outcome in ("held_out", "delayed_seen", "diversity"):
                    key = regime + "_objective_minus_random" + suffix + "_" + outcome
                    self.assertEqual(self.metrics[key], self.arms[regime, "objective", inherit][outcome]
                                     - self.arms[regime, "random", inherit][outcome])

    def test_panel_is_read_only_and_does_not_train(self):
        pop = [dict(brain=entities.make(k, 4, 8)) for k in entities.KINDS]
        for p in pop:
            b = p["brain"]
            entities.predict(b, 3, 2)
            entities.learn(b, 3, 2, 0)
        frozen = deepcopy(pop)
        with patch.object(entities, "learn", side_effect=AssertionError):
            values = _panel(pop, self.data["held_out_queries"])
            self.assertEqual(values, _panel(pop, self.data["held_out_queries"]))
        self.assertEqual(pop, frozen)
