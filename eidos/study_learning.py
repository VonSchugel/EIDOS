"""Intervention-based tests of prediction, recurrence, transfer and surprise."""
from math import fsum
from collections import Counter
from itertools import product
from math import log2
from random import Random
from statistics import mean

from . import entities
from .worlds import stream as seeded_stream


def _rename(op, labels):
    renamed = [None] * len(op)
    for x, y in enumerate(op):
        renamed[labels[x]] = labels[y]
    return renamed


def _word(ops, pair, x):
    return ops[pair[1]][ops[pair[0]][x]]


def _fit(brain, rows):
    for x, action, y in rows:
        entities.predict(brain, x, action)
        entities.learn(brain, x, action, y)
    return brain


def _score(brain, rows):
    # Every probe starts from the same frozen memory and parameters.
    return mean(entities.predict(dict(brain, memory=[]), x, a) == y for x, a, y in rows)


def latent_spread(brain):
    """Feature variation on every label with a common zero-memory start."""
    rows = []
    for obs in range(brain["n"]):
        probe = dict(brain, memory=[])
        entities.predict(probe, obs, 0)
        rows.append(probe["latent"])
    axes = [[v - mean(axis) for v in axis] for axis in zip(*rows)]
    covariance = [[fsum(a*b for a, b in zip(x, y))/len(rows) for x in axes] for y in axes]
    trace = fsum(row[i] for i, row in enumerate(covariance))
    norm2 = fsum(x*x for row in covariance for x in row)
    return trace / len(axes), trace**2 / norm2 if norm2 else 0.0


def discovery(seed):
    rng = seeded_stream(seed, "discovery")
    n = 11
    labels = range(n)
    base = [rng.sample(labels, n) for _ in range(2)]
    words = list(product(range(2), repeat=2))
    hidden = rng.choice(words)
    third = [_word(base, hidden, x) for x in labels]
    anchors = rng.sample(labels, 3)
    held_out = [x for x in labels if x not in anchors]
    training = [(x, a, op[x]) for a, op in enumerate(base) for x in labels]
    training.extend((x, 2, third[x]) for x in anchors)
    stream = [row for _ in range(12) for row in rng.sample(training, len(training))]
    candidates = [w for w in words if all(_word(base, w, x) == third[x] for x in anchors)]
    # Fixed symbolic search sees only the two observed primitive tables and support.
    picked = candidates[0]
    perm = rng.sample(labels, n)
    iso = [_rename(op, perm) for op in base]
    iso_queries = [(perm[x], 2, perm[third[x]]) for x in held_out]
    clean_iso = [row for row in iso_queries if row[0] not in anchors]
    original = [(x, 2, third[x]) for x in held_out]
    metrics = {
        "candidate_count": len(candidates), "clean_isomorphic_size": len(clean_iso),
        "symbolic_held_out": mean(_word(base, picked, x) == y for x, a, y in original),
        "symbolic_isomorphic": mean(_word(iso, picked, x) == y for x, a, y in iso_queries),
        "random_held_out": mean(rng.randrange(n) == y for x, a, y in original),
        "chance": 1 / n,
    }
    larger = [rng.sample(range(17), 17) for _ in range(2)]
    metrics["symbolic_larger"] = mean(
        _word(larger, picked, x) == _word(larger, hidden, x) for x in range(17)
    )
    changed = rng.choice([w for w in words if w != hidden])
    metrics["symbolic_broken_law"] = mean(
        _word(larger, picked, x) == _word(larger, changed, x) for x in range(17)
    )
    for kind in ("fsm", "table", "latent"):
        brain = _fit(entities.make(kind, seed, n), stream)
        if kind == "latent":
            metrics["latent_variance"], metrics["latent_participation"] = latent_spread(brain)
            metrics["initial_variance"], metrics["initial_participation"] = latent_spread(
                entities.make(kind, seed, n))
        metrics[kind + "_seen"] = _score(brain, training)
        metrics[kind + "_held_out"] = _score(brain, original)
        # Supply the same complete target primitives given to symbolic search.
        primitives = [(x, a, op[x]) for a, op in enumerate(iso) for x in labels]
        _fit(brain, primitives * 3)
        metrics[kind + "_isomorphic"] = _score(brain, iso_queries)
        metrics[kind + "_clean_isomorphic"] = _score(brain, clean_iso)
    metrics["effect"] = metrics["latent_held_out"] - metrics["table_held_out"]
    return {
        "metrics": metrics,
        "description": "Latent minus table accuracy on eight unseen inputs of a hidden composition.",
        "caveat": "Symbolic search knows the four candidate programs. Relabeling can expose old label pairs by chance.",
        "details": {"support": anchors, "held_out": held_out, "hidden_word": hidden,
                    "inferred_word": picked, "relabeling": perm, "primitives": base},
    }


def depth(seed):
    rng = seeded_stream(seed, "depth")
    metrics, details = {}, []
    for n in (4, 6, 8):
        # Same number of examples, same alphabet width in the encoder.
        ops = [rng.sample(range(n), n) for _ in range(3)]
        rows = [(x, a, op[x]) for a, op in enumerate(ops) for x in range(n)]
        model = entities.make("latent", seed, n, depth=3, adaptive=False)
        for i in range(36):
            model["depth"] = rng.randrange(1, 7)
            _fit(model, [rng.choice(rows)])
        test = rng.sample(rows, len(rows))

        def probe(row, limit, adaptive=False, minimum=1):
            x, a, y = row
            brain = dict(model, memory=[], adaptive=adaptive, depth=limit, min_depth=minimum)
            pred = entities.predict(brain, x, a)
            mse = mean((f - z) ** 2 for f, z in zip(brain["forecast"], entities.codebook(n)[y]))
            return int(pred == y), brain["steps"], mse

        budget = 3 * len(test)
        remaining, adapt, used, errors = budget, [], [], []
        for i, row in enumerate(test):
            later = len(test) - 1 - i
            lo, hi = max(1, remaining - 6 * later), min(6, remaining - later)
            hit, steps, mse = probe(row, hi, True, lo)
            adapt.append(hit)
            used.append(steps)
            errors.append(mse)
            remaining -= steps
        if remaining != 0:
            raise RuntimeError("Adaptive budget mismatch")
        shuffled = rng.sample(used, len(used))
        fixed = [probe(row, 3) for row in test]
        replay = [probe(row, k) for row, k in zip(test, shuffled)]
        if sum(v[1] for v in fixed) != budget or sum(v[1] for v in replay) != budget:
            raise RuntimeError("Fixed budget mismatch")
        metrics["adaptive_mse_" + str(n)] = mean(errors)
        metrics["fixed_mse_" + str(n)] = mean(row[2] for row in fixed)
        for arm, values in (("fixed", [v[0] for v in fixed]), ("adaptive", adapt),
                            ("shuffled", [v[0] for v in replay]),
                            ("shallow", [probe(row, 1)[0] for row in test]),
                            ("deep", [probe(row, 6)[0] for row in test])):
            metrics[arm + "_" + str(n)] = mean(values)
        details.append({"size": n, "trainable": entities.parameter_count(model),
                        "adaptive_schedule": used, "fixed_steps": budget,
                        "shuffled_schedule": shuffled, "test_order": test})
    for arm in ("adaptive", "fixed", "shuffled"):
        metrics[arm] = mean(metrics[arm + "_" + str(n)] for n in (4, 6, 8))
    metrics["effect"] = metrics["adaptive"] - metrics["fixed"]
    metrics["mse_difference"] = mean(metrics["adaptive_mse_" + str(n)] -
                                     metrics["fixed_mse_" + str(n)] for n in (4, 6, 8))
    metrics["step_budget"] = sum(d["fixed_steps"] for d in details)
    metrics["nonfixed_fraction"] = mean(k != 3 for d in details for k in d["adaptive_schedule"])
    return {
        "metrics": metrics,
        "description": "Adaptive minus fixed-depth accuracy, equal recurrent steps and weights at each size.",
        "caveat": "The budget matches recurrent updates, not wall time. Test inputs can occur during training. Halting is a heuristic.",
        "details": details,
    }


def transfer(seed):
    rng = Random(seed)
    n = 13
    cycle = rng.sample(range(n), n)
    a = [0] * n
    for i, x in enumerate(cycle):
        a[x] = cycle[(i + 1) % n]
    source = [a] + [rng.sample(range(n), n) for _ in range(2)]
    perm = rng.sample(range(n), n)
    target = [_rename(op, perm) for op in source]
    trained = _fit(entities.make("table", seed, n),
                   [(x, i, op[x]) for i, op in enumerate(source) for x in range(n)])
    # The adapter gets ONE correspondence and an observed target cycle. It reconstructs
    # the remaining correspondences by following predicted and observed successors.
    x, y = 0, perm[0]
    adapter = {}
    for _ in range(n):
        adapter[x] = y
        x, y = entities.predict(trained, x, 0), target[0][y]
    if len(adapter) != n or len(set(adapter.values())) != n:
        raise RuntimeError("Cycle alignment failed")
    support = [(x, 0, target[0][x]) for x in range(n)]
    queries = [(x, i, target[i][x]) for i in (1, 2) for x in range(n)]
    rng.shuffle(queries)
    stages = (0, 6, 13, 26)
    unrelated = [rng.sample(range(n), n) for _ in range(2)]
    broken = [(x, i, unrelated[i-1][x]) for x, i, _ in queries]
    curves = {}
    metrics = {}
    for arm in ("aligned", "raw", "cold"):
        model = entities.make("table", seed, n)
        if arm != "cold":
            mapping = adapter if arm == "aligned" else {i: i for i in range(n)}
            _fit(model, [(mapping[x], i, mapping[entities.predict(trained, x, i)])
                         for i in (1, 2) for x in range(n)])
        _fit(model, support)
        metrics[arm + "_broken_zero_shot"] = _score(model, broken)
        scores = []
        for t in range(len(queries) + 1):
            if t in stages:
                scores.append(_score(model, queries))
            if t < len(queries):
                _fit(model, [queries[t]])
        curves[arm] = scores
    # Secondary learned-weight transfer. The aligned model sees target labels
    # expressed in source coordinates on both sides of the prediction task.
    latent = entities.make("latent", seed, n)
    examples = [(x, i, op[x]) for i, op in enumerate(source) for x in range(n)]
    for _ in range(8):
        _fit(latent, rng.sample(examples, len(examples)))
    for arm in ("latent_aligned", "latent_raw", "latent_cold"):
        model = entities.make("latent", seed, n)
        if arm != "latent_cold":
            entities.teach(latent, model)
        inv = {v: k for k, v in adapter.items()} if arm == "latent_aligned" else dict(enumerate(range(n)))

        def translate(rows):
            return [(inv[x], i, inv[y]) for x, i, y in rows]

        _fit(model, translate(support))
        metrics[arm + "_broken_zero_shot"] = _score(model, translate(broken))
        panel = translate(queries)
        scores = []
        previous = 0
        for stage in stages:
            _fit(model, panel[previous:stage])
            scores.append(_score(model, panel))
            previous = stage
        curves[arm] = scores
    for arm, scores in curves.items():
        metrics[arm + "_zero_shot"] = scores[0]
        metrics[arm + "_final"] = scores[-1]
        metrics[arm + "_auc"] = fsum(
            (hi - lo) * (scores[i] + scores[i + 1]) / 2
            for i, (lo, hi) in enumerate(zip(stages, stages[1:]))
        ) / stages[-1]
    metrics["effect"] = metrics["aligned_auc"] - metrics["cold_auc"]
    return {
        "metrics": metrics,
        "description": "Aligned transfer minus cold-start accuracy area over the first 26 labeled target examples.",
        "caveat": "An anchor, a complete cycle and a hand-designed adapter are supplied. Later probes include seen pairs.",
        "details": {"target_examples": stages, "accuracy": curves, "anchor": [0, perm[0]],
                    "inferred_adapter": [adapter[i] for i in range(n)]},
    }


def _entropy(probabilities):
    return -fsum(p * log2(p) for p in probabilities if p > 0)


def _posterior(history):
    """Predictions and exact information gain under four constant laws plus iid noise."""
    weights = [float(all(v == i for v in history)) for i in range(4)] + [0.25 ** len(history)]
    normalized = [w / fsum(weights) for w in weights]
    pred = [w + normalized[-1] / 4 for w in normalized[:-1]]
    return pred, max(0, _entropy(pred) - 2 * normalized[-1])


def noisy_probe(seed):
    """Separate stationary bandit test. Actions are chosen before observing each outcome."""
    setup = Random(seed)
    laws = [[setup.randrange(4), setup.randrange(4)] for _ in range(12)]
    noise = [[setup.randrange(4) for _ in range(16)] for _ in laws]
    metrics = {}
    for policy in ("passive", "random", "novelty", "error", "progress", "information"):
        rng = Random(seed + 1)
        counts, visited = Counter(), set()
        for context, constants in enumerate(laws):
            history = [[], [], []]
            last = [1.0] * 3
            progress = [1.0] * 3
            for t in range(16):
                predictions = [_posterior(h) for h in history]
                scores = {
                    "passive": [1, 0, 0], "random": [0, 0, 0],
                    "novelty": [-len(h) for h in history],
                    "error": last, "progress": progress,
                    "information": [gain for _, gain in predictions],
                }[policy]
                a = rng.choice([i for i in range(3) if scores[i] == max(scores)])
                y = constants[a] if a < 2 else noise[context][t]
                error = 1 - predictions[a][0][y]
                progress[a] = max(0, last[a] - error)
                last[a] = error
                history[a].append(y)
                if a < 2:
                    visited.add((context, a))
                counts[a] += 1
        metrics["noise_" + policy] = counts[2] / 192
        metrics["coverage_" + policy] = len(visited) / 24
    return metrics


def adaptation(seed):
    rng = Random(seed)
    n = 8
    before = [rng.sample(range(n), n) for _ in range(3)]
    after = [[(v + rng.randrange(1, n)) % n for v in op] for op in before]
    switch = rng.randrange(96, 129)
    prompts = [(rng.randrange(n), rng.randrange(3)) for _ in range(switch + 96)]

    def trial(mode, changing):
        brain = entities.make("table", seed, n)
        seen, correct, alarms, errors = set(), [], [], []
        for t, (x, a) in enumerate(prompts):
            if mode == "oracle" and t == switch:
                brain = entities.make("table", seed, n)
                seen.clear()
            y = (after if changing and t >= switch else before)[a][x]
            hit = int(entities.predict(brain, x, a) == y)
            correct.append(hit)
            if (x, a) in seen:
                errors.append(1 - hit)
            if mode == "detector" and sum(errors[-5:]) >= 3:
                alarms.append(t)
                brain = entities.make("table", seed, n)
                seen.clear()
                errors.clear()
                entities.predict(brain, x, a)
            seen.add((x, a))
            entities.learn(brain, x, a, y)
        return correct, alarms

    metrics = {}
    curves = {}
    for mode in ("continuous", "detector", "oracle"):
        correctness, alarms = trial(mode, True)
        metrics[mode + "_pre"] = mean(correctness[switch - 32:switch])
        metrics[mode + "_post"] = mean(correctness[switch:])
        metrics[mode + "_late"] = mean(correctness[-32:])
        curves[mode] = [mean(correctness[i:i + 16]) for i in range(switch - 32, switch + 96, 16)]
        if mode == "detector":
            delays = [t - switch + 1 for t in alarms if t >= switch]
            metrics["detected"] = int(bool(delays))
            metrics["detection_delay_capped"] = min(delays, default=96)
    stable, false_alarms = trial("detector", False)
    metrics["stationary_false_alarms"] = len(false_alarms)
    metrics["stationary_post"] = mean(stable[switch:])
    metrics["effect"] = metrics["detector_post"] - metrics["continuous_post"]
    metrics.update(noisy_probe(seed))
    return {
        "metrics": metrics,
        "description": "Surprise-triggered reset minus continuous table accuracy over 96 trials after a hidden law change.",
        "caveat": "The detector is programmed. Noise and coverage metrics are from a separate stationary exploration probe.",
        "details": {"switch_at_zero_based": switch, "window_size": 16,
                    "window_start_relative": -32, "accuracy": curves},
    }
