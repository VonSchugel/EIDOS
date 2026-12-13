"""Finite-state closure, resource accounting, explicit permissions and deterministic replay."""
import copy
import json
import unittest

from eidos.config import default_config, validate, CHANNELS
from eidos.engine import Engine, canonical
from eidos.worlds import DYNAMICS, Move, materialize, stream


def simple(kind="algebraic", **settings):
    w = dict(id="Z", kind=kind, entities=["latent", "table"])
    w.update(settings)
    return dict(seed=92, worlds=[w])


def connected(kind):
    cfg = default_config(19)
    cfg["worlds"] = cfg["worlds"][:2]
    if kind == "structural":
        cfg["worlds"][0]["kind"] = "constructive"
    cfg["channels"] = [dict(kind=kind, source="Cayley", target="Nexus", period=2)]
    return cfg


class Worlds(unittest.TestCase):
    def test_closure(self):
        rng = stream(9, "closure")
        for kind, dynamics in DYNAMICS.items():
            for n in range(2, 65):
                if kind in ("logical", "causal") and n & (n-1):
                    with self.assertRaises(ValueError):
                        Engine(simple(kind, size=n))
                    continue
                spec = validate(simple(kind, size=n))["worlds"][0]
                world = materialize(spec, 1)
                for law in (0, 1, 30, 110, 255):
                    world["law"] = law
                    for x in range(n):
                        for a in range(3):
                            y = dynamics.move(world, Move("tester", x, a), rng)
                            self.assertIn(y, range(n), (kind, n, x, a, law))
                            if kind == "combinatorial":
                                self.assertEqual(bin(x).count("1"), bin(y).count("1"))

    def test_manual_rules_and_obscured_labels(self):
        cfg = simple(size=3, labels=[1, 2, 0], rules=[[1, 0, 0], [2, 1, 1], [0, 2, 2]],
                     policy="passive")
        e = Engine(cfg)
        for _ in range(5):
            for event in e.step():
                self.assertEqual((event["obs"]+1) % 3, event["target"])

    def test_inverse(self):
        for n in range(2, 65):
            w = validate(simple(size=n, law=82))["worlds"][0]
            f = lambda x, a: DYNAMICS["algebraic"].move(w, Move("", x, a), None)
            for x in range(n):
                self.assertEqual(f(f(x, 0), 1), x)
                self.assertEqual(f(f(x, 2), 2), x)

    def test_rule_90_and_boundaries(self):
        for boundary, expected in (("fixed", [0, 1, 0, 0]), ("wrap", [0, 1, 0, 1])):
            cfg = simple("cellular", size=4, law=90, initial=[1, 0, 0, 0],
                         energy=0, stock=0, recharge=0, boundary=boundary)
            engine = Engine(cfg)
            engine.step()
            self.assertEqual(engine.worlds["Z"]["values"], expected)
            for _ in range(18):
                engine.step()
            self.assertEqual(len(engine.worlds["Z"]["rows"]), 16)

    def test_no_illegal_input(self):
        for patch in [dict(id="<script>"), dict(size=True), dict(law=-1),
                      dict(entities=["import"]), dict(depth=17), dict(energy=4097),
                      dict(mutable=False, drift=0.01), dict(noise=float("nan")),
                      dict(period=0), dict(learning=1), dict(policy="eval"), dict(size=65),
                      dict(labels=[0]*8), dict(rules=[[0, 1, 8]]*8),
                      dict(schedule=[{"tick": 1, "law": 1}, {"tick": 1, "law": 1}]),
                      dict(entities=["table"]*33), dict(objective="os")]:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                Engine(simple(**patch))
        for malformed in ({"seed": 0, "worlds": [], "script": ""}, [], None,
                          {"seed": False, "worlds": [{}]}, {"seed": 3, "worlds": [None]}):
            with self.assertRaises(ValueError):
                Engine(malformed)

    def test_evolution_and_drift_sorted_replay(self):
        cfg = default_config(58)
        cfg["worlds"].reverse()
        cfg["evolution"].update(mode="novelty", interval=5, inherit=True)
        for w in cfg["worlds"]:
            w.update(noise=.4, policy="information", drift=.3, mixed=True,
                     schedule=[dict(tick=18, law=47), dict(tick=27, law=163)])
        first = Engine(cfg)
        for _ in range(14):
            first.step()
        second = Engine.restore(json.loads(canonical(first.snapshot())))
        for _ in range(40):
            self.assertEqual(first.step(), second.step())
            self.assertEqual(first.snapshot(), second.snapshot())
        self.assertEqual(len(first.population), 12)
        self.assertEqual(len({a["id"] for a in first.population}), 12)

    def test_resource_conservation(self):
        cfg = connected("resource")
        for w in cfg["worlds"]:
            w.update(energy=2, stock=6, recharge=0)
        e = Engine(cfg)
        remaining = 28
        for _ in range(30):
            events = e.step()
            remaining -= sum(ev["type"] == "action" for ev in events)
            self.assertEqual(remaining, sum(a["energy"] for a in e.population) +
                             sum(w["stock"] for w in e.worlds.values()))
        self.assertTrue(any(ev["type"] == "idle" for ev in events))

    def test_learning_and_mutability_switches(self):
        e = Engine(simple(learning=False, mutable=False))
        weights = copy.deepcopy(e.population[0]["brain"]["weights"])
        for _ in range(7):
            e.step()
        self.assertEqual(weights, e.population[0]["brain"]["weights"])
        self.assertFalse(e.population[1]["brain"]["evidence"])
        with self.assertRaises(ValueError):
            e.intervene(dict(world="Z", stock=0))

    def test_observer_and_tick_cap(self):
        e = Engine(simple())
        e.observers.append(lambda metrics, events: events.clear())
        self.assertEqual(len(e.step()), 2)
        e.tick = 4096
        with self.assertRaises(ValueError):
            e.step()


class Permissions(unittest.TestCase):
    def test_all_channels(self):
        for name in CHANNELS:
            with self.subTest(name=name):
                e = Engine(connected(name))
                self.assertFalse(any(ev["type"] == name for ev in e.step()))
                log = [ev for ev in e.step() if ev["type"] == name]
                self.assertEqual(len(log), 1)
                self.assertEqual((log[0]["source"], log[0]["target"]), ("Cayley", "Nexus"))
                if name == "alignment":
                    # One observation cannot establish the full eight-state backbone.
                    self.assertFalse(log[0]["applied"])
                    self.assertIn("backbone", log[0]["reason"])
                else:
                    self.assertTrue(log[0]["applied"])
                for _ in range(12):
                    e.step()
                self.assertEqual(len(e.population), 8)
                self.assertTrue(e.residents("Cayley"))
                self.assertEqual(len({a["id"] for a in e.population}), 8)

    def test_permission_limits(self):
        for kind in ("evolutionary", "structural", "educational", "migration"):
            cfg = connected(kind)
            cfg["worlds"][0]["size"] = 9
            with self.assertRaises(ValueError):
                Engine(cfg)
        for patch in ({"source": "Unknown"}, {"kind": "network"}, {"period": 0},
                      {"target": "Cayley"}, {"map": [4]}, {"map": [8]*8}):
            cfg = connected("information")
            cfg["channels"][0].update(patch)
            with self.assertRaises(ValueError):
                Engine(cfg)
        cfg = connected("hierarchical")
        cfg["channels"].append(dict(kind="hierarchical", source="Nexus", target="Cayley"))
        with self.assertRaises(ValueError):
            Engine(cfg)

    def test_partial_channel(self):
        cfg = connected("information")
        cfg["channels"][0]["map"] = [None]*8
        e = Engine(cfg)
        e.step()
        self.assertFalse(e.step()[0]["applied"])
        self.assertTrue(all(a["signal"] is None for a in e.population))

    def test_no_ambient_influence(self):
        cfg = connected("information")
        cfg["channels"] = []
        a = Engine(cfg)
        cfg["worlds"] = cfg["worlds"][1:]
        b = Engine(cfg)
        for _ in range(32):
            self.assertEqual([ev for ev in a.step() if ev["world"] == "Nexus"], b.step())
        self.assertEqual(a.residents("Nexus"), b.population)

    def test_graph_copy_does_not_alias(self):
        e = Engine(connected("structural"))
        e.step()
        event = e.step()[0]
        node = event["value"]
        self.assertIsNot(e.worlds["Cayley"]["rules"][node], e.worlds["Nexus"]["rules"][node])

    def test_custom_universe(self):
        class Constant(type(DYNAMICS["algebraic"])):
            def move(self, world, move, rng):
                return 1
        DYNAMICS["constant"] = Constant()
        self.addCleanup(DYNAMICS.pop, "constant")
        self.assertTrue(all(ev["target"] == 1 for ev in Engine(simple("constant")).step()))
