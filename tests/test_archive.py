"""Archive durability and intervention semantics alongside HTTP integration."""
import http.client
import io
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from eidos.archive import Archive
from eidos.engine import default_config, Engine, digest
from eidos.server import Lab
from eidos.measure import summarize


class Ledger(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.path = Path(td.name) / "records.db"
        self.db = Archive(self.path)
        self.addCleanup(self.db.close)
        self.cfg = default_config(72)
        self.cfg["evolution"].update(mode="objective", interval=8)
        self.run = self.db.new(self.cfg)

    def test_restart_and_independent_batches(self):
        engine = self.db.advance(self.run, 23)
        self.db.close()
        other = Archive(self.path)
        self.addCleanup(other.close)
        self.assertEqual(engine.snapshot(), other.read(self.run).snapshot())
        other.advance(self.run, 8)
        other.advance(self.run, 17)
        self.assertEqual(other.verify(self.run)["verified_frames"], 49)
        ref = other.new(self.cfg)
        self.assertEqual(other.advance(ref, 48).snapshot(), other.read(self.run).snapshot())
        self.assertEqual(other.view(ref)["lineage"], other.view(self.run)["lineage"])

    def test_fork_exact_counterfactuals(self):
        original = self.db.advance(self.run, 53)
        ref = self.db.branch(self.run, 21, {})
        self.assertEqual(self.db.advance(ref, 32).snapshot(), original.snapshot())
        changes = {"world": "Cayley", "stock": 0, "law": 2, "learning": False}
        other = self.db.branch(self.run, 21, changes)
        self.assertNotEqual(self.db.advance(other, 32).snapshot(), original.snapshot())
        self.assertEqual(self.db.read(self.run).snapshot(), original.snapshot())
        self.assertEqual(self.db.verify(other)["verified_frames"], 33)
        with self.assertRaises(ValueError):
            self.db.read(other, 20)
        with self.assertRaises(ValueError):
            self.db.advance(self.run, 2, expected=0)

    def test_atomic_transaction(self):
        self.db.advance(self.run, 5)
        original = Engine.step
        def fail_on_7(e):
            if e.tick == 6:
                raise ValueError("deliberate failure")
            return original(e)
        with patch.object(Engine, "step", fail_on_7), self.assertRaises(ValueError):
            self.db.advance(self.run, 20)
        self.assertEqual(self.db.verify(self.run)["verified_frames"], 6)

    def test_corruption_is_detected(self):
        self.db.advance(self.run, 21)
        with self.db.db:
            self.db.db.execute("UPDATE frames SET events='[]' WHERE tick=8")
        with self.assertRaisesRegex(ValueError, "tick 8"):
            self.db.verify(self.run)

    def test_export(self):
        buf = io.StringIO()
        self.db.advance(self.run, 3)
        self.db.export(self.run, buf)
        rows = [json.loads(line) for line in buf.getvalue().splitlines()]
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0]["config"]["seed"], 72)
        self.assertEqual(rows[4]["metrics"]["trials"], 36)

    def test_bootstrap_resamples_seeds(self):
        records = [dict(description="", caveat="", metrics=dict(effect=x), seed=i)
                   for i, x in enumerate((1, 1, -1, -1))]
        self.assertEqual(summarize(records)["percentile95"], [-1.0, 1.0])
        self.assertIsNone(summarize(records[:1])["percentile95"])


class Endpoint(unittest.TestCase):
    def setUp(self):
        archive = Archive(":memory:")
        self.addCleanup(archive.close)
        self.lab = Lab(archive, 0)
        self.addCleanup(self.lab.server_close)
        self.thread = threading.Thread(target=self.lab.serve_forever, args=(.02,), daemon=True)
        self.thread.start()
        self.addCleanup(self.lab.shutdown)

    def request(self, path, body=None, status=200, **headers):
        conn = http.client.HTTPConnection(*self.lab.server_address, timeout=5)
        if body is not None:
            headers.setdefault("Content-Type", "application/json")
        try:
            conn.request("GET" if body is None else "POST", path,
                         None if body is None else json.dumps(body), headers)
            result = conn.getresponse()
            data = result.read()
            self.assertEqual(result.status, status, data[:300])
            if path in ("/", "/style.css", "/app.js"):
                return data
            return json.loads(data)
        finally:
            conn.close()

    def test_http_lifecycle(self):
        for path in ["/", "/style.css", "/app.js"]:
            self.assertTrue(self.request(path))
        state = self.request("/api/state")
        self.assertEqual((state["tick"], len(state["titles"])), (48, 13))
        self.request("/api/step", dict(run=1, tick=48, count=2))
        self.request("/api/step", dict(run=1, tick=48, count=2), 400)
        earlier = self.request("/api/state?run=1&tick=4")
        self.assertEqual(earlier["head"], 50)
        branch = self.request("/api/branch", dict(run=1, tick=4, changes=dict(world="Cayley", law=7)))
        self.assertEqual(branch["worlds"][0]["law"], 7)
        self.assertEqual(self.request("/api/load", dict(run=1))["tick"], 50)
        self.assertEqual(self.request("/api/new", dict(config=default_config(12)))["tick"], 0)
        result = self.request("/api/study", dict(code="EXP-004", seed=300))
        self.assertEqual(result["metrics"], self.request("/api/archive")["studies"][0]["metrics"])
        self.request("/api/stop", {})
        self.thread.join(timeout=2)
        self.assertFalse(self.thread.is_alive())

    def test_rejections(self):
        for i in range(12):
            self.request("/api/step", {"payload": "x"*(i*200)}, 403, Origin="http://other.invalid")
        self.request("/api/state", status=403, Host="other.invalid")
        self.request("/api/step", {}, 400, **{"Content-Type": "text/plain"})
        self.request("/api/new", dict(config={"worlds": []}), 400)
        self.request("/api/step", dict(count=17, run=1, tick=48), 400)
        self.request("/api/step", dict(count=1, run=1, tick=None), 400)
        self.request("/api/study", dict(code="os", seed=2), 400)
        self.request("/api/state?run=999", status=400)
        self.request("/../eidos/engine.py", status=400)
        self.assertEqual(self.request("/api/state")["tick"], 48)
