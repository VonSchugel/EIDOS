"""Archive compatibility, stored panels and the local study API."""
import unittest

from eidos.archive import Archive
from eidos.experiments import run
from eidos.measure import summarize
from eidos.server import Lab


class Panels(unittest.TestCase):
    def setUp(self):
        self.db = Archive(":memory:")
        self.addCleanup(self.db.close)
        self.lab = Lab(self.db, 0)
        self.addCleanup(self.lab.server_close)

    def test_stored_summary_digest_and_bounds(self):
        studies = [run("EXP-011", i) for i in (66, 67)]
        ids = [self.db.study(s)["id"] for s in studies]
        report = self.lab.dispatch("/api/summary", {}, {"ids":ids})
        self.assertEqual(report["seeds"], [66, 67])
        self.assertEqual(report["by_seed"], summarize(studies)["by_seed"])
        self.assertIn("support_effect", report["secondary"])
        saved = self.lab.dispatch("/api/study", {"id":[str(ids[0])]}, None)
        self.assertEqual(saved["details"], studies[0]["details"])
        self.assertFalse(self.db.listing()["has_more"])
        self.assertNotIn("details", self.db.listing()["studies"][0])

    def test_repeated_mixed_or_unknown_records(self):
        a, b = [self.db.study(run(c, 80))["id"] for c in ("EXP-011","EXP-004")]
        repeat = self.db.study(run("EXP-011", 80))["id"]
        self.db.source = "different"
        c = self.db.study(run("EXP-011", 81))["id"]
        for bad_ids in ([], [a], [a, b], [a, repeat], [a, c], [a, a],
                        [a, True], [a, 9999], [a]*129):
            with self.assertRaises(ValueError):
                self.db.summarize_studies(bad_ids)

    def test_archive_pages(self):
        sample = run("EXP-004", 50)
        for _ in range(52):
            self.db.study(sample)
        self.db.study(run("EXP-011", 80))
        first = self.lab.dispatch("/api/archive", {"code":["EXP-004"]}, None)
        second = self.lab.dispatch("/api/archive", {"code":["EXP-004"],"offset":["50"]}, None)
        self.assertTrue(first["has_more"])
        self.assertFalse(second["has_more"])
        self.assertEqual(len(first["studies"]), 50)
        self.assertEqual([r["id"] for r in second["studies"]], [2, 1])
        with self.assertRaises(ValueError):
            self.lab.dispatch("/api/archive", {"code":["EXP-999"]}, None)
        with self.assertRaises(ValueError):
            self.lab.dispatch("/api/archive", {"offset":["-1"]}, None)

    def test_legacy_records_do_not_need_conversion(self):
        # Keep this test runnable in an installed wheel with no sample archives.
        self.db.study(run("EXP-004", 90))
        self.db.db.execute("UPDATE runs SET version='0.1.0',source='old' WHERE run=1")
        self.db.db.commit()
        self.assertFalse(self.db.verify(1)["source_matches"])
        self.assertEqual(self.db.view(1)["version"], "0.1.0")
        self.assertEqual(self.db.study_by_id(1)["seed"], 90)
        self.db.db.execute("UPDATE runs SET version='99.0'")
        with self.assertRaises(ValueError):
            self.db.get(1)
