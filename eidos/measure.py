"""Replication, paired pilot summaries and on-device measurements."""
from math import fsum
import math
import os
import platform
import random
import statistics
import sys
import tempfile
import time
import tracemalloc
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import __version__
from .archive import Archive, fingerprint
from .config import default_config, integer, require
from .engine import Engine, digest
from .experiments import TITLES, STAGE_TWO, run


def interval95(effects):
    n = len(effects)
    if n < 2:
        return None
    rng = random.Random(8128)
    boot = sorted(fsum(rng.choices(effects, k=n)) / n for _ in range(4000))
    return [boot[100], boot[3899]]


def secondary(records):
    code = records[0].get("code")
    if code == "EXP-011":
        pairs = {name: (name, None) for name in ("negative_effect", "support_effect",
                 "over_uniform", "over_symbolic", "specificity")}
        pairs["over_scrambled"] = ("learned_0", "scrambled_0")
    elif code == "EXP-012":
        pairs = dict(over_shuffled=("adaptive", "shuffled"),
                     timing=("adaptive", "cue_shuffle"),
                     long_large=("adaptive_long_large", "fixed_long_large"),
                     oracle_room=("oracle", "adaptive"),
                     learned_routing=("oracle", "untrained"))
    elif code == "EXP-013":
        pairs = {name: (name, None) for name in records[0]["metrics"]
                 if "_inheritance_" in name or "_objective_minus_random_" in name
                 or ("_last_copy_" in name and not name.endswith("_transfers"))}
    else:
        return {}
    output = {}
    for name, (a, b) in pairs.items():
        values = [r["metrics"][a] - (r["metrics"][b] if b else 0) for r in records]
        output[name] = dict(mean=statistics.mean(values), percentile95=interval95(values))
    return output


def summarize(records):
    """The resampling unit is an independently seeded paired contrast."""
    effects = [row["metrics"]["effect"] for row in records]
    n = len(effects)
    interval = interval95(effects)
    metrics = {k: statistics.mean(r["metrics"][k] for r in records) for k in records[0]["metrics"]}
    average = statistics.mean(effects)
    sd = math.sqrt(fsum((x-average)**2 for x in effects)/(n-1)) if n > 1 else None
    result = dict(description=records[0]["description"], caveat=records[0]["caveat"],
                n=n, effect=average, median=statistics.median(effects), sd=sd,
                percentile95=interval, wins=sum(x > 0 for x in effects),
                ties=sum(x == 0 for x in effects), means=metrics,
                by_seed=[dict(seed=r["seed"], effect=r["metrics"]["effect"],
                              digest=digest(r)) for r in records])
    if records[0].get("code") in STAGE_TWO:
        result["secondary"] = secondary(records)
    return result


def _one(task):
    return run(*task)


def pilot(archive, code, seed, repeats, workers=1):
    integer(repeats, "repeats", 1, 128)
    integer(workers, "workers", 1, 4)
    integer(seed, "seed", 0, 2147483648-repeats)
    codes = STAGE_TWO if code == "stage2" else list(TITLES) if code == "all" else [code]
    tasks = [(c, s) for c in codes for s in range(seed, seed+repeats)]
    records = {c: [] for c in codes}

    def record(iterator):
        for row in iterator:
            archive.study(row)
            records[row["code"]].append(row)
    if workers == 1:
        record(map(_one, tasks))
    else:
        with ProcessPoolExecutor(max_workers=workers) as executor:
            record(executor.map(_one, tasks))
    return dict(version=__version__, source=archive.source, python=platform.python_version(),
                method="Paired seed means. 4000 percentile bootstrap resamples, RNG 8128. Exploratory, no multiplicity correction.",
                results={c: summarize(rows) for c, rows in records.items()})


def replicate(report, workers=1):
    """Recompute an entire fixed protocol panel without modifying any archive."""
    require(type(report) is dict and type(report.get("results")) is dict, "Expected a pilot report")
    results = report["results"]
    require(bool(results) and set(results) <= set(TITLES), "Unknown or missing protocols")
    tasks = []
    for code, summary in results.items():
        require(type(summary) is dict and type(summary.get("by_seed")) is list, "Expected per-seed records")
        rows = summary["by_seed"]
        integer(len(rows), "number of seeds", 1, 128)
        for row in rows:
            require(type(row) is dict, "Missing seed")
            tasks.append((code, integer(row.get("seed"), "seed", 0, 2147483647)))
    integer(workers, "workers", 1, 4)
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            records = list(pool.map(_one, tasks))
    else:
        records = list(map(_one, tasks))
    for code in results:
        observed = summarize([r for r in records if r["code"] == code])
        require(digest(observed) == digest(results[code]), f"{code} replication mismatch")
    return dict(verified_studies=len(tasks), source_matches=report.get("source") == fingerprint())


def machine():
    result = dict(system=platform.system(), os_release=platform.release(),
                  python=platform.python_version(), logical_processors=os.cpu_count(),
                  cpu=platform.processor())
    if sys.platform == "win32":
        import ctypes
        import winreg
        for key, prop, name in ((r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
                                 "ProcessorNameString", "cpu"),
                                (r"HARDWARE\DESCRIPTION\System\BIOS", "SystemProductName", "model")):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as h:
                    result[name] = winreg.QueryValueEx(h, prop)[0].strip()
            except OSError:
                pass
        fields = (ctypes.c_ulonglong * 8)()
        fields[0] = ctypes.sizeof(fields)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(fields)):
            result["physical_ram_bytes"] = fields[1]
    return result


def benchmark(ticks=256):
    integer(ticks, "ticks", 32, 4096)
    config = default_config()
    config["evolution"]["mode"] = "quality_diversity"
    fresh = Engine(config)
    for _ in range(16):
        fresh.step()
    report = dict(version=__version__, source=fingerprint(), machine=machine(), ticks=ticks,
                  population=12, config=config, warmup=16)
    samples = []
    for _ in range(3):
        engine = Engine(config)
        start = time.perf_counter()
        for _ in range(ticks):
            engine.step()
        samples.append(time.perf_counter() - start)
    report.update(engine_seconds=samples, median_ticks_second=ticks/statistics.median(samples),
                  action_count=engine.trials, state=digest(engine.snapshot()))
    latencies = []
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "check.db"
        tracemalloc.start()
        db = Archive(path)
        try:
            rid = db.new(config)
            db.advance(rid, ticks)
            report["peak_python_mib"] = tracemalloc.get_traced_memory()[1] / 2**20
            tracemalloc.stop()
            report["db_bytes"] = path.stat().st_size
            report["verify"] = db.verify(rid)
            rid = db.new(config)
            for _ in range(ticks):
                start = time.perf_counter()
                live = db.advance(rid, 1)
                db.view(rid, engine=live)
                latencies.append(1000*(time.perf_counter() - start))
            if not digest(live.snapshot()) == report["state"] == report["verify"]["state_sha256"]:
                raise RuntimeError("Batch and interactive runs disagree")
        finally:
            if tracemalloc.is_tracing():
                tracemalloc.stop()
            db.close()
    report.update(persistent_step_median_ms=statistics.median(latencies),
                  persistent_step_p95_ms=sorted(latencies)[math.ceil(0.95*ticks)-1],
                  persistent_step_max_ms=max(latencies))
    return report
