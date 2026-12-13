"""Small synthetic panels and deliberately resealed case edits."""

from contextlib import closing
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import audit_studies
from eidos.experiments import run
from eidos.measure import summarize


class StudyAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Generate a single synthetic case per protocol once. No distributed data needed.
        cls.examples = {code: run(code, 53) for code in audit_studies.CHECKS}

    def setUp(self):
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.db = Path(root.name) / "temporary archive.sqlite3"
        self.report = Path(root.name) / "panel.json"
        self.records = deepcopy(self.examples)

    def write(self, *codes):
        results = {}
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("CREATE TABLE IF NOT EXISTS studies(code TEXT,seed INTEGER,result TEXT)")
            for code in codes:
                case = self.records[code]
                results[code] = summarize([case])
                stored = dict(case, source="archive metadata", id=14, eidos="test", created="now")
                db.execute("INSERT INTO studies VALUES(?,?,?)",
                           (code, case["seed"], json.dumps(stored)))
            db.commit()
        self.report.write_text(json.dumps({"results": results}), encoding="utf-8")
        return results

    def test_isolated_cli_and_archive_bytes(self):
        self.write(*self.records)
        before = hashlib.sha256(self.db.read_bytes()).digest()
        cmd = [sys.executable, "-I", audit_studies.__file__, str(self.db), str(self.report)]
        proc = subprocess.run(cmd, capture_output=True, timeout=15, cwd=self.db.parent)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertEqual(out["verified_studies"], 3)
        self.assertEqual({k: v["scored_cases"] for k, v in out["results"].items()},
                         {"EXP-011": 72, "EXP-012": 144, "EXP-013": 768})
        self.assertEqual(before, hashlib.sha256(self.db.read_bytes()).digest())
        self.assertEqual(set(self.db.parent.iterdir()), {self.db, self.report})

    def test_subset_and_duplicate_matching(self):
        self.write(*self.records)
        # A second revision for the same requested seed and unrelated rows can coexist.
        self.records["EXP-011"]["title"] += " revision"
        self.write("EXP-011", "EXP-012")
        check = audit_studies.audit(self.db, self.report, ["EXP-011"])
        self.assertEqual(set(check["results"]), {"EXP-011"})
        self.assertEqual(audit_studies.audit(self.db, self.report)["verified_studies"], 2)
        with self.assertRaisesRegex(ValueError, "protocol selection"):
            audit_studies.audit(self.db, self.report, ["EXP-013"])

    def test_bad_hash_missing_seed_and_aggregate_tampering(self):
        results = self.write("EXP-011")
        for key, bad, reason in [
                ("digest", "00", "digest"), ("seed", 301, "missing study"),
                ("effect", -7, "reported seed effect"), ("wins", 5, "wins"),
                ("mean", 9, "mean effect"), ("percentile95", [0, 0], "interval")]:
            panel = deepcopy(results)
            row = panel["EXP-011"]
            if key in {"digest", "seed", "effect"}:
                row["by_seed"][0][key] = bad
            else:
                row["effect" if key == "mean" else key] = bad
            self.report.write_text(json.dumps({"results": panel}), encoding="utf-8")
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, reason):
                audit_studies.audit(self.db, self.report)

    def test_resealed_false_primary_effect(self):
        for code, result in self.records.items():
            result["metrics"]["effect"] += 0.1
            self.write(code)
            with self.subTest(code=code), self.assertRaisesRegex(ValueError, "primary contrast"):
                audit_studies.audit(self.db, self.report)

    def test_resealed_alignment_predictions(self):
        forecasts = self.records["EXP-011"]["details"]["cases"][0]["predictions"]
        forecasts[0] = (forecasts[0] + 1) % 24
        self.write("EXP-011")
        with self.assertRaisesRegex(ValueError, "forecasts"):
            audit_studies.audit(self.db, self.report)

    def test_resealed_depth_mismatch(self):
        self.records["EXP-012"]["details"]["trials"][0]["depths"]["fixed"] = 4
        self.write("EXP-012")
        with self.assertRaisesRegex(ValueError, "depth assignment"):
            audit_studies.audit(self.db, self.report)

    def test_resealed_probe_contamination(self):
        d = self.records["EXP-013"]["details"]
        d["tapes"][0][0] = d["held_out_queries"][1]
        self.write("EXP-013")
        with self.assertRaisesRegex(ValueError, "probes overlap"):
            audit_studies.audit(self.db, self.report)

    def test_resealed_age_and_target_changes(self):
        detail = self.records["EXP-013"]["details"]["arms"][2]
        person = detail["history"][2]["residents"][0]
        person["age"] += 1
        self.write("EXP-013")
        with self.assertRaisesRegex(ValueError, "resident age"):
            audit_studies.audit(self.db, self.report)
        person["age"] -= 1
        detail["held_out_targets"][0] = (detail["held_out_targets"][0] + 1) % 8
        self.write("EXP-013")
        with self.assertRaisesRegex(ValueError, "held-out target"):
            audit_studies.audit(self.db, self.report)
