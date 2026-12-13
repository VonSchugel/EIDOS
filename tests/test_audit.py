import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import audit
from eidos.archive import Archive
from eidos.config import default_config


def as_stream(rows):
    return io.StringIO("".join(json.dumps(row) + "\n" for row in rows))


def action(row, world="Cayley"):
    return next(e for e in row["events"] if e["type"] == "action" and e["world"] == world)


class TestAudit(unittest.TestCase):
    def setUp(self):
        self.db = Archive(":memory:")
        self.addCleanup(self.db.close)
        self.root = self.db.new(default_config(32))
        self.end = self.db.advance(self.root, 8)

    def export(self, run=None):
        out = io.StringIO()
        self.db.export(run or self.root, out)
        return [json.loads(line) for line in out.getvalue().splitlines()]

    def test_clean_and_empty_runs(self):
        result = audit.audit(as_stream(self.export()))
        self.assertEqual(result["hits"], self.end.hits)
        self.assertEqual(result["trials"], self.end.trials)
        self.assertEqual(result["frames"], 9)
        self.assertEqual(result["algebraic_checked"], 32)
        self.assertEqual(result["channel_events"], 4)
        self.assertEqual(result["internal_steps"],
                         sum(row["metrics"]["compute"] for row in self.export()[1:]))
        root = self.db.new(default_config())
        self.assertEqual(audit.audit(as_stream(self.export(root)))["actions_checked"], 0)

    def test_standalone_interpreter(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "events.jsonl"
            path.write_text(as_stream(self.export()).getvalue(), encoding="utf-8")
            command = [sys.executable, "-I", str(Path(audit.__file__).resolve()), str(path)]
            valid = subprocess.run(command, cwd=folder, capture_output=True, timeout=10)
            self.assertEqual(valid.returncode, 0, valid.stderr)
            self.assertTrue(json.loads(valid.stdout)["ok"])
            path.write_text("{}", encoding="utf-8")
            invalid = subprocess.run(command, cwd=folder, capture_output=True, timeout=10)
            self.assertNotEqual(invalid.returncode, 0)
            self.assertIn(b"line 1", invalid.stderr)

    def test_nested_branches_retain_parent_counters(self):
        first = self.db.branch(self.root, 5, dict(world="Cayley", law=8, noise=0.9))
        self.db.advance(first, 9)
        second = self.db.branch(first, 7, dict(world="Nexus", stock=2))
        base = self.db.read(second)
        final = self.db.advance(second, 6)
        result = audit.audit(as_stream(self.export(second)))
        self.assertEqual(result["inherited_trials"], base.trials)
        self.assertEqual(result["inherited_hits"], base.hits)
        self.assertEqual(result["actions_checked"], final.trials - base.trials)
        self.assertEqual(result["algebraic_checked"], 0)
        rows = self.export(second)
        rows[1]["events"][0]["stock"] = 7
        with self.assertRaisesRegex(ValueError, "intervention"):
            audit.audit(as_stream(rows))

    def test_law_drifts_schedules_causal_channels_and_permutations(self):
        cfg = default_config()
        cfg["worlds"][0].update(labels=[3, 1, 2, 0, 4, 7, 6, 5], drift=1,
                                schedule=[{"tick": 4, "law": 18}])
        cfg["channels"].append(dict(source="Nexus", target="Cayley", kind="causal"))
        cfg["evolution"].update(mode="novelty", interval=4)
        root = self.db.new(cfg)
        self.db.advance(root, 12)
        rows = self.export(root)
        self.assertEqual(audit.audit(as_stream(rows))["algebraic_checked"], 48)
        child = self.db.branch(root, 3, dict(world="Cayley", law=21))
        self.db.advance(child, 5)
        self.assertEqual(audit.audit(as_stream(self.export(child)))["algebraic_checked"], 20)
        drift = next(e for e in rows[2]["events"] if e["type"] == "drift")
        drift["law"] = drift["before"] ^ 3
        with self.assertRaisesRegex(ValueError, "drift"):
            audit.audit(as_stream(rows))

    def test_custom_algebraic_rules(self):
        cfg = default_config()
        cfg["worlds"][0].update(rules=[[i, i, 7-i] for i in range(8)])
        root = self.db.new(cfg)
        self.db.advance(root, 8)
        self.assertEqual(audit.audit(as_stream(self.export(root)))["algebraic_checked"], 32)

    def test_all_channel_types_and_clock_holds(self):
        cfg = default_config()
        cfg["worlds"][0]["kind"] = "constructive"
        cfg["channels"] = [dict(source="Cayley", target="Nexus", kind=kind, period=2)
                           for kind in sorted(audit.CHANNELS)]
        root = self.db.new(cfg)
        self.db.advance(root, 12)
        self.assertEqual(audit.audit(as_stream(self.export(root)))["channel_events"], 6*len(audit.CHANNELS))

    def test_consistent_but_wrong_successor(self):
        rows = self.export()
        event = action(rows[2])
        event["target"] = next(i for i in range(8) if i != event["target"])
        event["prediction"] = (event["target"] + int(not event["correct"])) % 8
        with self.assertRaisesRegex(ValueError, "transition"):
            audit.audit(as_stream(rows))
        self.assertEqual(audit.audit(as_stream(rows), transitions=False)["algebraic_checked"], 0)

    def test_event_and_metric_tampering(self):
        for field, value in (("obs", 8), ("action", -1), ("target", True),
                             ("prediction", 8), ("signal", -1), ("steps", 17),
                             ("tick", 3), ("correct", 1)):
            rows = self.export()
            action(rows[2])[field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "line 3"):
                audit.audit(as_stream(rows))
        for field in ("trials", "compute", "hits", "accuracy"):
            rows = self.export()
            rows[4]["metrics"][field] += 1
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "line 5"):
                audit.audit(as_stream(rows))

    def test_channel_permissions_and_timing(self):
        for tamper in ("remove", "inject", "retime", "redirect", "misroute", "alter"):
            rows = self.export()
            events = rows[4]["events"]
            info = next(e for e in events if e["type"] == "information")
            if tamper == "remove":
                events.remove(info)
            elif tamper == "inject":
                events.insert(0, info.copy())
            elif tamper == "retime":
                rows[2]["events"].insert(0, dict(info, tick=1))
            elif tamper == "redirect":
                info["target"] = "Lattice"
            elif tamper == "misroute":
                info["world"] = "Lattice"
            else:
                info["value"] = (info["value"] + 1) % 8
            with self.subTest(tamper=tamper), self.assertRaises(ValueError):
                audit.audit(as_stream(rows))

    def test_parse_errors_or_invalid_frame_sequence(self):
        rows = self.export()
        for stream in (as_stream(rows[:-1]), as_stream(rows + [rows[-1]]),
                       as_stream(rows[:3] + rows[4:]), io.StringIO(""),
                       io.StringIO('{"run":1,"run":1}'), io.StringIO('{"v":NaN}'),
                       io.StringIO(" " * (audit.MAX_LINE + 1))):
            with self.assertRaises(ValueError):
                audit.audit(stream)
