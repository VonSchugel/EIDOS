"""EXP-012. Endpoint-trained recurrent pointers and a noisy learned halt signal."""
from collections import Counter
from math import exp, fsum, log
from typing import NamedTuple

from .worlds import stream


SIZES = (8, 16, 32)
LENGTHS = (2, 4, 6, 8)
REPLICATES = 12
HORIZON = 8
FIXED = 5
ARMS = ("adaptive", "fixed", "shuffled", "oracle", "untrained", "rewired", "cue_shuffle")


class Observation(NamedTuple):
    """The only episode data accessible to a learned controller."""
    start: int
    # Three relations indexed by source, None for a missing primitive edge.
    support: tuple
    # All eight frames have the same shape, including post-answer distractors.
    tape: tuple


class Truth(NamedTuple):
    length: int
    answer: int
    covered: bool
    generator: str


class Model(NamedTuple):
    logits: tuple
    stop: tuple


def _average(values):
    values = list(values)
    return fsum(values) / len(values)


def _rename(op, perm):
    result = [None] * len(op)
    for x, y in enumerate(op):
        if y is not None:
            result[perm[x]] = perm[y]
    return tuple(result)


def _relation(rng, n, family):
    if family == "permutation":
        return tuple(rng.sample(range(n), n))
    if family == "cycle":
        order = rng.sample(range(n), n)
        result = [None] * n
        for i, x in enumerate(order):
            result[x] = order[(i + 1) % n]
        return tuple(result)
    if family == "affine":
        # Odd multipliers are invertible at every power-of-two size in this study.
        a, b = rng.randrange(3, n, 2), rng.randrange(1, n, 2)
        return tuple((a * x + b) % n for x in range(n))
    raise ValueError("Unknown generator")


def _episode(rng, n, length, family, lexicon, signature):
    labels = rng.sample(range(n), n)
    full = tuple(_rename(_relation(rng, n, family), labels) for _ in range(3))
    public = []
    for op in full:
        # Sample the observation mask independently of the start and requested word.
        masked = set(rng.sample(range(n), 0 if family == "permutation" else n // 8))
        public.append(tuple(None if x in masked else y for x, y in enumerate(op)))
    x = start = rng.randrange(n)
    covered = True
    tape = []
    for t in range(1, HORIZON + 1):
        glyph = rng.randrange(3)
        sign = 1 if t == length else -1
        sensor = tuple(sign * s * (-1 if rng.random() < 0.16 else 1) for s in signature)
        tape.append((glyph, sensor))
        if t <= length:
            relation = lexicon[glyph]
            if public[relation][x] is None:
                covered = False
            x = full[relation][x]
    return Observation(start, tuple(public), tuple(tape)), Truth(length, x, covered, family)


def _start(obs):
    return [float(i == obs.start) for i in range(len(obs.support[0]))]


def _softmax(row):
    offset = max(row)
    weights = [exp(v - offset) for v in row]
    total = fsum(weights)
    return tuple(v / total for v in weights)


def _advance(pointer, support, probs):
    """One recurrent update. Missing arcs retain their mass at the source."""
    arrivals = [[] for _ in pointer]
    for p, op in zip(probs, support):
        for i, y in enumerate(op):
            arrivals[i if y is None else y].append(pointer[i] * p)
    return [fsum(incoming) for incoming in arrivals]


def _likelihood(logits, obs, length, target):
    """Exact gradient of endpoint log likelihood through the latent path sum.

    Training words have fully observed primitive tables. No intermediate
    destinations or correct relation indices enter this computation.
    """
    probs = [_softmax(row) for row in logits]
    history = []
    pointer = _start(obs)
    for glyph, _ in obs.tape[:length]:
        history.append((glyph, pointer))
        pointer = _advance(pointer, obs.support, probs[glyph])
    likelihood = pointer[target]
    if not likelihood > 0:
        raise ValueError("Impossible training endpoint")
    grad = [[0.0] * 3 for _ in logits]
    future = [float(i == target) for i in range(len(pointer))]
    for glyph, before in reversed(history):
        # Forward-backward posterior over the relation chosen at this step.
        p = probs[glyph]
        for j, op in enumerate(obs.support):
            evidence = fsum(before[i] * future[y] for i, y in enumerate(op))
            grad[glyph][j] += p[j] * (evidence / likelihood - 1)
        future = [fsum(p[j] * future[op[i]] for j, op in enumerate(obs.support))
                  for i in range(len(pointer))]
    return log(likelihood), grad


def _stop_score(stop, sensor):
    return stop[0] + fsum(w * x for w, x in zip(stop[1:], sensor))


def _train(seed, lexicon, signature):
    init = stream(seed, "composition", "init")
    logits = [[init.uniform(-0.05, 0.05) for _ in range(3)] for _ in range(3)]
    stop = [0.0] * 6
    prior = Model(tuple(tuple(row) for row in logits), tuple(stop))
    examples = [_episode(stream(seed, "composition", "train", i),
                         8, 2 + i % 3, "permutation", lexicon, signature)
                for i in range(96)]
    losses = []
    for epoch in range(3):
        rng = stream(seed, "composition", "order", epoch)
        endpoint_loss, halt_loss = [], []
        for obs, truth in rng.sample(examples, len(examples)):
            ll, grad = _likelihood(logits, obs, truth.length, truth.answer)
            endpoint_loss.append(-ll)
            for row, slope in zip(logits, grad):
                for j, value in enumerate(slope):
                    row[j] += 0.25 * value
            # A distinct supervised task. The endpoint gradient never sees the cue.
            for t, (_, sensor) in enumerate(obs.tape[:truth.length], 1):
                y = int(t == truth.length)
                score = _stop_score(stop, sensor)
                halt_loss.append(log(1 + exp(score)) - y * score)
                error = y - 1 / (1 + exp(-score))
                for j, value in enumerate((1,) + sensor):
                    stop[j] += 0.08 * error * value
        losses.append({"epoch": epoch + 1, "online_endpoint_nll": _average(endpoint_loss),
                       "online_halt_nll": _average(halt_loss)})
    model = Model(tuple(tuple(row) for row in logits), tuple(stop))
    report = {"words": len(examples), "sizes": [8], "lengths": [2, 3, 4],
              "generator": "permutation", "epochs": len(losses), "losses": losses,
              "endpoint_updates": len(losses) * len(examples),
              "halt_updates": len(losses) * sum(t.length for _, t in examples),
              "attention": [list(_softmax(row)) for row in logits],
              "halt_weights": stop, "true_relation_by_glyph": list(lexicon)}
    return model, prior, report


def _read(model, obs, low, high, *, adaptive=False, use_last=False):
    """Stream one local frame per update, with no access to a true endpoint."""
    if not 2 <= low <= high <= HORIZON:
        raise ValueError("Depth outside the panel quota")
    pointer = _start(obs)
    selected, best_score = None, -1.0
    for depth in range(1, high + 1):
        glyph, sensor = obs.tape[depth - 1]
        pointer = _advance(pointer, obs.support, _softmax(model.logits[glyph]))
        score = _stop_score(model.stop, sensor)
        # Fixed and shuffled schedules can also retain an early candidate.
        if depth >= 2 and score >= 0 and score > best_score:
            selected, best_score = pointer, score
        if adaptive and depth >= low and score >= 0:
            break
    readout = pointer if use_last or selected is None else selected
    return max(range(len(pointer)), key=readout.__getitem__), depth


def _symbolic(obs, length, lexicon):
    x = obs.start
    for glyph, _ in obs.tape[:length]:
        y = obs.support[lexicon[glyph]][x]
        if y is not None:
            x = y
    return x


def _rewire(obs, rng):
    support = []
    for op in obs.support:
        values = [y for y in op if y is not None]
        rng.shuffle(values)
        support.append(tuple(None if y is None else values.pop() for y in op))
    return obs._replace(support=tuple(support))


def _disrupt(obs, rng):
    """Preserve the cue and instruction marginals, break their time alignment."""
    sensors = [s for _, s in obs.tape]
    rng.shuffle(sensors)
    return obs._replace(tape=tuple((glyph, s) for (glyph, _), s in zip(obs.tape, sensors)))


def _adaptive(model, observations):
    remaining = FIXED * len(observations)
    out = []
    for i, obs in enumerate(observations):
        later = len(observations) - i - 1
        lo = max(2, remaining - HORIZON * later)
        hi = min(HORIZON, remaining - 2 * later)
        result = _read(model, obs, lo, hi, adaptive=True)
        out.append(result)
        remaining -= result[1]
    if remaining != 0:
        raise RuntimeError("Unspent adaptive quota")
    return out


def _panel(seed, n, model, prior, lexicon, signature):
    pairs = [_episode(stream(seed, "composition", "test", n, length, i), n, length,
                      "cycle" if i % 2 == 0 else "affine", lexicon, signature)
             for length in LENGTHS for i in range(REPLICATES)]
    order = stream(seed, "composition", "mix", n)
    order.shuffle(pairs)
    adaptive = _adaptive(model, [obs for obs, _ in pairs])
    disrupted = _adaptive(model, [_disrupt(obs, stream(seed, "composition", "cue", n, i))
                                  for i, (obs, _) in enumerate(pairs)])
    shuffled = order.sample([k for _, k in adaptive], len(pairs))
    work = Counter()
    rows = []
    for i, (obs, truth) in enumerate(pairs):
        k = truth.length
        changed = _rewire(obs, stream(seed, "composition", "rewire", n, i))
        runs = {
            "adaptive": adaptive[i],
            "cue_shuffle": disrupted[i],
            "fixed": _read(model, obs, FIXED, FIXED),
            "shuffled": _read(model, obs, shuffled[i], shuffled[i]),
            "oracle": _read(model, obs, k, k, use_last=True),
            "untrained": _read(prior, obs, k, k, use_last=True),
            "rewired": _read(model, changed, k, k, use_last=True),
        }
        answers = {"symbolic": _symbolic(obs, k, lexicon)}
        depths = {}
        for arm, (guess, depth) in runs.items():
            answers[arm] = guess
            depths[arm] = depth
            work[arm] += depth
        rows.append({"size": n, "length": k, "family": truth.generator,
                     "covered": truth.covered, "target": truth.answer,
                     "answers": answers, "depths": depths})
    if any(work[arm] != FIXED * len(rows) for arm in ARMS):
        raise RuntimeError("Unmatched work across depth conditions")
    return rows, {"size": n, "updates": dict(work),
                  "edge_slots": {arm: 3 * n * work[arm] for arm in ARMS}}


def _scores(rows):
    result = {arm: _average(r["answers"][arm] == r["target"] for r in rows)
              for arm in ARMS + ("symbolic",)}
    result["coverage"] = _average(r["covered"] for r in rows)
    result["mean_depth"] = _average(r["depths"]["adaptive"] for r in rows)
    return result


def composition(seed):
    """Primary estimand is paired accuracy at equal recurrent update cost."""
    codes = stream(seed, "composition", "codes")
    lexicon = tuple(codes.sample(range(3), 3))
    signature = tuple(codes.choice((-1, 1)) for _ in range(5))
    model, prior, training = _train(seed, lexicon, signature)
    trials, work, cells = [], [], []
    for n in SIZES:
        panel, cost = _panel(seed, n, model, prior, lexicon, signature)
        work.append(cost)
        trials.extend(panel)
        for length in LENGTHS:
            subset = [row for row in panel if row["length"] == length]
            cells.append(dict(size=n, length=length, n=len(subset), **_scores(subset)))
    metrics = _scores(trials)
    metrics["effect"] = metrics["adaptive"] - metrics["fixed"]
    metrics["trainable"] = sum(map(len, model.logits)) + len(model.stop)
    metrics["step_budget"] = sum(w["updates"]["adaptive"] for w in work)
    metrics["edge_slots"] = sum(w["edge_slots"]["adaptive"] for w in work)
    metrics["exact_halt"] = _average(r["depths"]["adaptive"] == r["length"] for r in trials)
    metrics["training_nll"] = training["losses"][-1]["online_endpoint_nll"]
    for name, predicate in (
        ("long_large", lambda r: r["length"] > 4 and r["size"] > 8),
        ("cycle", lambda r: r["family"] == "cycle"),
        ("affine", lambda r: r["family"] == "affine"),
    ):
        subset = _scores([r for r in trials if predicate(r)])
        metrics.update({arm + "_" + name: subset[arm] for arm in ("adaptive", "fixed", "oracle")})
    return {
        "metrics": metrics,
        "description": "Adaptive minus fixed-five endpoint accuracy at matched recurrent work across sizes and word lengths.",
        "caveat": "The pointer update is supplied and end cues are supervised. Missing edges can obscure the answer even at oracle depth.",
        "details": {"cells": cells, "training": training, "work": work, "trials": trials},
    }
