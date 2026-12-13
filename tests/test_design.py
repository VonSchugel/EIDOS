import copy
import json
import unittest
from pathlib import Path

from eidos.config import default_config
from eidos.design import derive
from eidos.engine import Engine, digest
from eidos.experiments import run
from eidos.evolution import evolve
from eidos.worlds import stream


class Design(unittest.TestCase):
    def test_readymade(self):
        folder = Path(__file__).resolve().parents[1] / "examples"
        cfg = json.loads((folder / "ecology.json").read_text())
        edits = json.loads((folder / "isolate.json").read_text())
        copy_cfg = copy.deepcopy(cfg)
        engine = Engine(cfg)
        observed = set()
        for _ in range(110):
            observed.update(ev["type"] for ev in engine.step())
        self.assertTrue({c["kind"] for c in cfg["channels"]}.issubset(observed))
        self.assertFalse(derive(cfg, edits)["channels"])
        self.assertEqual(copy_cfg, cfg)

    def test_safe_algebra_of_specs(self):
        c = default_config()
        edits = [{"op":"isolate","world":"Nexus"}, {"op":"clone","world":"Nexus","as":"Delta"}]
        cfg = derive(c, edits)
        self.assertEqual(cfg["worlds"][1]["rules"], cfg["worlds"][3]["rules"])
        merged = derive(cfg, [dict(op="merge", world="Delta", into="Nexus")])
        self.assertEqual(len(merged["worlds"][1]["entities"]), 8)
        self.assertEqual(len(cfg["worlds"][1]["entities"]), 4)
        with self.assertRaises(ValueError):
            derive(cfg, [dict(op="modify", world="Delta", set={"law": 99}),
                         dict(op="merge", world="Delta", into="Nexus")])
        with self.assertRaises(ValueError):
            derive(cfg, [dict(op="connect", channel=dict(kind="exec", source="Delta", target="Nexus"))])
        edited = derive(cfg, [dict(op="remove", world="Delta"), dict(op="connect",
                          channel=dict(kind="resource", source="Nexus",target="Cayley"))])
        self.assertEqual(len(edited["worlds"]), 3)

    def test_assortative_mating(self):
        for seed in range(14):
            pop = Engine(default_config(seed)).residents("Cayley")
            for a in pop:
                a["age"] = 12
            parents = {a["id"]:a["brain"]["kind"] for a in pop}
            events = evolve(pop, "objective", stream(seed), 5, assortative=True)
            self.assertTrue(all(e["partner"] is None or parents[e["partner"]] == parents[e["parent"]]
                                for e in events if e["type"] == "birth"))

    def test_latent_diagnostics(self):
        metrics = run("EXP-001", 9)["metrics"]
        self.assertGreater(metrics["latent_variance"], 0)
        self.assertTrue(1 <= metrics["latent_participation"] <= 10.0001)
        result = run("EXP-005", 9)
        self.assertEqual(digest(result), digest(run("EXP-005", 9)))
        self.assertEqual(len(result["details"]["accuracy"]["latent_aligned"]), 4)
