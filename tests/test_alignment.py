"""Independent boundary, equivariance and causal controls for EXP-011 and its live channel."""
import io
import json
import unittest
from copy import deepcopy
from pathlib import Path

import audit
from eidos import entities
from eidos.alignment import (align, calibrate, cycle, matrix, pair, permute, predictions,
                            symbolic, transfer)
from eidos.archive import Archive
from eidos.engine import Engine
from eidos.experiments import run
from eidos.worlds import stream


def example():
    return json.loads((Path(__file__).resolve().parents[1] / "examples/alignment.json").read_text())


def train_table(graph):
    brain = entities.make("table", 7, len(graph))
    for x, row in enumerate(graph):
        for a, y in enumerate(row):
            entities.predict(brain, x, a)
            entities.learn(brain, x, a, y)
    return brain


class Alignment(unittest.TestCase):
    def test_cycle_and_bad_support(self):
        self.assertIsNone(cycle([[0, 1]]*4))
        self.assertIsNone(cycle([[1, 0], [None, 0], [3, 2], [0, 1]]))
        graph = [[1, 1], [2, 1], [3, 2], [0, 1]]
        for bad in ([(0, 0), (1, 0)], [(0, 1), (0, 2)], [(0, 4)]):
            with self.assertRaises(ValueError):
                matrix(graph, graph, bad)

    def test_symmetry_without_anchors(self):
        for n in (4, 8, 24, 64):
            graph = [[(i+1)%n, None] for i in range(n)]
            truth = stream(n, "test").sample(range(n), n)
            target = permute(graph, truth)
            for match in (align, symbolic):
                self.assertEqual(match(graph, target), [None]*n)
                self.assertEqual(match(graph, target, [(0, truth[0])]), truth)

    def test_independent_relabeling(self):
        for seed in range(8):
            rng = stream(seed, "test")
            left, right, truth = pair(rng, 24, True)
            a, b = [rng.sample(range(24), 24) for _ in range(2)]
            pairs = [(0, truth[0])] if seed % 2 else []
            base = align(left, right, pairs)
            transformed = align(permute(left, a), permute(right, b),
                                [(a[x], b[y]) for x, y in pairs])
            self.assertEqual([transformed[a[i]] for i in range(24)],
                             [None if t is None else b[t] for t in base])

    def test_evaluator(self):
        for seed in (0, 11, 2147483647):
            result = run("EXP-011", seed)
            d = result["details"]
            self.assertEqual(len(d["cases"]), 3)
            self.assertEqual(sum(y is None for x, y in d["target"]), 6)
            self.assertEqual(d["symmetric_mapping"], [None]*24)
            self.assertNotEqual(d["weights"], d["scrambled_weights"])
            for k, case in zip([0, 1, 3], d["cases"]):
                self.assertEqual(len(case["anchors"]), k)
                mapping = case["mapping"]
                self.assertEqual(len(set(mapping)-{None}), sum(j is not None for j in mapping))
                # Score with a separate loop and a persistence fallback.
                scores = list(range(24))
                for i, j in enumerate(d["source_operation"]):
                    self.assertEqual(d["evaluated_operation"][d["truth"][i]], d["truth"][j])
                    if mapping[i] is not None and mapping[j] is not None:
                        scores[mapping[i]] = mapping[j]
                self.assertEqual(scores, case["predictions"])
                rate = sum(a == b for a, b in zip(scores, d["evaluated_operation"]))/24
                self.assertEqual(rate, case["scores"]["learned"])

    def test_no_target_response_in_alignment(self):
        g = example()["worlds"][0]["rules"]
        source, target = train_table(g), train_table([row[:2] for row in g])
        before = deepcopy(target["evidence"])
        observed = transfer(source, target)
        self.assertEqual(observed["mapping"], list(range(8)))
        self.assertEqual(target["evidence"], before)
        self.assertEqual(entities.predict(target, 0, 2), g[0][2])
        entities.learn(target, 0, 2, 3)
        self.assertEqual(entities.predict(target, 0, 2), 3)
        self.assertEqual(transfer(source, target)["mapping"], observed["mapping"])
        self.assertNotIn("2", target["alignment"])

    def test_abstention_revokes_hints(self):
        g = example()["worlds"][0]["rules"]
        source, target = train_table(g), train_table([row[:2] for row in g])
        self.assertEqual(transfer(source, target)["value"], 8)
        entities.predict(target, 0, 0)
        entities.learn(target, 0, 0, 7)
        event = transfer(source, target)
        self.assertFalse(event["applied"])
        self.assertEqual(event["removed"], 8)
        self.assertEqual(entities.predict(target, 0, 2), 0)

    def test_live_permission_ablation(self):
        c = example()
        left = Engine(c)
        c["channels"].clear()
        right = Engine(c)
        first = {}
        for _ in range(108):
            l, r = left.step(), right.step()
            la, ra = [[ev for ev in log if ev["type"]=="action"] for log in (l, r)]
            self.assertEqual([(ev["actor"], ev["obs"], ev["action"], ev["target"]) for ev in la],
                             [(ev["actor"], ev["obs"], ev["action"], ev["target"]) for ev in ra])
            for x, y in zip(la, ra):
                if x["world"] == "Mirror" and x["action"] == 2:
                    first.setdefault(x["obs"], (x["correct"], y["correct"]))
        self.assertEqual(len(first), 8)
        self.assertEqual(set(first.values()), {(True, False)})

    def test_archive_and_audit(self):
        db = Archive(":memory:")
        self.addCleanup(db.close)
        rid = db.new(example())
        db.advance(rid, 51)
        fork = db.branch(rid, 49, {})
        self.assertEqual(db.advance(fork, 47).snapshot(), db.advance(rid, 45).snapshot())
        self.assertEqual(db.verify(rid)["verified_frames"], 97)
        buf = io.StringIO()
        db.export(rid, buf)
        self.assertEqual(audit.audit(io.StringIO(buf.getvalue()))["channel_events"], 16)
        rows = [json.loads(line) for line in buf.getvalue().splitlines()]
        link = next(ev for r in rows[1:] for ev in r["events"]
                    if ev["type"] == "alignment" and ev["value"] == 8)
        link["mapping"][1] = link["mapping"][0]
        with self.assertRaises(ValueError):
            audit.audit(io.StringIO("\n".join(map(json.dumps, rows))))
