"""Build the self-contained viewer of the fixed stage 2 panel, offline."""
from pathlib import Path
import json
import sqlite3
from contextlib import closing
from statistics import mean
from eidos.engine import digest

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"


def collect():
    summary = json.loads((RESULTS / "stage2.json").read_text(encoding="utf8"))
    packed = []
    with closing(sqlite3.connect((RESULTS/"stage2.sqlite3").as_uri()+"?mode=ro", uri=True)) as db:
        for code, result in summary["results"].items():
            rows = []
            for sample in result["by_seed"]:
                row = db.execute("SELECT result FROM studies WHERE code=? AND seed=?",
                                 (code,sample["seed"])).fetchone()
                full = json.loads(row[0])
                record = {k:v for k,v in full.items() if k not in ("created","eidos","source")}
                if digest(record) != sample["digest"]:
                    raise ValueError("Study does not match the summary")
                metrics = record["metrics"]
                part = dict(seed=sample["seed"], m=metrics)
                if code == "EXP-012":
                    part["cells"] = record["details"]["cells"]
                rows.append(part)
            panel = dict(code=code, effect=result["effect"], ci=result["percentile95"],
                         above=result["wins"], tied=result["ties"], rows=rows,
                         m=result["means"])
            if code=="EXP-012":
                panel["cells"] = [{k:mean(r["cells"][j][k] for r in rows) for k in cell}
                                  for j,cell in enumerate(rows[0]["cells"])]
            packed.append(panel)
    return packed


if __name__ == "__main__":
    data = json.dumps(collect(), separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    template = (ROOT/"docs"/"stage2-template.html.in").read_text(encoding="utf8")
    (RESULTS/"stage2.html").write_bytes(template.replace("__DATA__", data).encode())
