from pathlib import Path
import tempfile
import unittest

from eidos.__main__ import execute, parser
from eidos.measure import replicate


class CommandLine(unittest.TestCase):
    def test_simulate_branch_export(self):
        with tempfile.TemporaryDirectory() as td:
            def invoke(*args):
                return execute(parser().parse_args(["--db", str(Path(td)/"data.db"), *args]))
            first = invoke("simulate", "--steps", "6")
            child = invoke("branch", "1", "4", "--steps", "7",
                           "--changes", '{"world":"Cayley","law":4}')
            self.assertEqual((first["run"], child["run"], child["tick"]), (1, 2, 11))
            output = Path(td)/"branch.jsonl"
            invoke("export", "2", str(output))
            self.assertEqual(len(output.read_text().splitlines()), 9)
            self.assertEqual(invoke("verify", "2")["verified_frames"], 8)

    def test_pilot_tampering(self):
        args = parser().parse_args(["--db", ":memory:", "pilot", "EXP-004", "--repeats", "2"])
        report = execute(args)
        self.assertEqual(replicate(report)["verified_studies"], 2)
        report["results"]["EXP-004"]["effect"] = 3
        with self.assertRaises(ValueError):
            replicate(report)
