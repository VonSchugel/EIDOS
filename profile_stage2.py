"""Local CPU timings for the second-stage protocols and depth inference."""
import json
import statistics
import time
from eidos.archive import fingerprint
from eidos.experiments import STAGE_TWO, run
from eidos.measure import machine
from eidos import study_composition as task
from eidos.worlds import stream


def prepared(seed):
    codes = stream(seed, "composition", "codes")
    lexicon = tuple(codes.sample(range(3), 3))
    signature = tuple(codes.choice((-1, 1)) for _ in range(5))
    model = task._train(seed, lexicon, signature)[0]
    panels = []
    for n in task.SIZES:
        cases = [task._episode(stream(seed, "composition", "test", n, length, i), n, length,
                               "cycle" if i % 2 == 0 else "affine", lexicon, signature)[0]
                 for length in task.LENGTHS for i in range(task.REPLICATES)]
        stream(seed, "composition", "mix", n).shuffle(cases)
        panels.append(cases)
    return model, panels


def infer(data, adaptive):
    model, panels = data
    for cases in panels:
        if adaptive:
            answers = task._adaptive(model, cases)
        else:
            answers = [task._read(model, x, task.FIXED, task.FIXED) for x in cases]
        if sum(k for _, k in answers) != len(cases)*task.FIXED:
            raise ValueError("Unmatched recurrent budget")


def benchmark():
    timings = {}
    for code in STAGE_TWO:
        run(code, 870)
        values = []
        for seed in range(871, 876):
            start = time.perf_counter()
            run(code, seed)
            values.append((time.perf_counter()-start)*1000)
        timings[code] = dict(ms=values, median_ms=statistics.median(values))
    data = [prepared(seed) for seed in range(871, 876)]
    rows = {k: [] for k in ("adaptive", "fixed")}
    for arm in rows:
        infer(data[0], arm=="adaptive")
    for i in range(6):
        order = list(rows)[::(-1 if i % 2 else 1)]
        for arm in order:
            wall, cpu = time.perf_counter(), time.process_time()
            for batch in data:
                infer(batch, arm=="adaptive")
            rows[arm].append(dict(wall_ms=(time.perf_counter()-wall)*200,
                                  cpu_ms=(time.process_time()-cpu)*200))
    for arm in rows:
        samples = rows[arm]
        rows[arm] = dict(samples=samples,
                         median_wall_ms=statistics.median(r["wall_ms"] for r in samples),
                         mean_cpu_ms=statistics.mean(r["cpu_ms"] for r in samples))
    return dict(machine=machine(), source=fingerprint(), protocols=timings,
                seed_range=[871,875], depth_inference=rows,
                method="Single process. Full protocol wall time after one warmup. Inference per 144 queries, six alternating blocks of five seeds. Excludes training, generation, scoring, storage and rendering.")


if __name__ == "__main__":
    print(json.dumps(benchmark(), indent=2))
