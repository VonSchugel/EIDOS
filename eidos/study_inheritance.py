"""EXP-013. Match age, training prompts and replacement frequency across selectors."""

from collections import Counter
from copy import deepcopy
from math import fsum

from . import entities, evolution
from .worlds import stream


_KINDS = ("random", "fsm", "table", "latent", "table", "latent", "table", "latent")
_GENERATIONS = 4
_SIZE = 8
_SELECTORS = ("random", "objective", "niche")
_REGIMES = ("stationary", "shifted")


def _design(seed):
    """Draw the global split before generating any labels or outcome laws."""
    split = stream(seed, "013", "split")
    held_out, training = [], []
    for a in range(3):
        partition = split.sample(range(_SIZE), _SIZE)
        held_out.extend([[x, a] for x in partition[:2]])
        training.extend([[x, a] for x in partition[2:]])
    tapes = [stream(seed, "013", "tape", g).sample(training, len(training))
             for g in range(_GENERATIONS)]
    laws = stream(seed, "013", "laws")
    labels = laws.sample(range(_SIZE), _SIZE)
    initial = laws.sample(range(_SIZE), 3)
    delta = laws.randrange(1, _SIZE)
    offsets = dict(stationary=initial, shifted=[(x + delta) % _SIZE for x in initial])
    founders = [
        dict(id=f"g0.{i}", kind=kind, seed=stream(seed, "013", "init", i).randrange(2**31))
        for i, kind in enumerate(_KINDS)
    ]
    return dict(founders=founders, labels=labels, offsets=offsets,
                held_out_queries=held_out, tapes=tapes)


def _target(design, regime, x, action):
    labels = design["labels"]
    shift = design["offsets"][regime][action]
    return labels[(labels.index(x) + shift) % _SIZE]


def _resident(uid, brain):
    return dict(id=uid, brain=brain, energy=16, counts=[0, 0, 0], age=0, correct=0)


def _advance(population, prompts, generation):
    """All agents see the same forced actions. Only training outcomes reach selection."""
    steps = hits = 0
    for agent in population:
        brain = agent["brain"]
        for x, action, target in prompts:
            forecast = entities.predict(brain, x, action)
            hit = int(forecast == target)
            steps += brain["steps"]
            hits += hit
            agent["age"] += 1
            agent["correct"] += hit
            agent["counts"][action] += 1
            entities.learn(brain, x, action, target)
    kinds = dict(Counter(p["brain"]["kind"] for p in population))
    diversity = 1 - fsum((count / len(population))**2 for count in kinds.values())
    actions = len(population) * len(prompts)
    return dict(generation=generation, age=population[0]["age"], actions=actions,
                correct=hits, steps=steps, kinds=kinds, diversity=diversity,
                residents=[dict(id=p["id"], age=p["age"], correct=p["correct"],
                                counts=p["counts"][:]) for p in population])


def _replace(population, seed, generation, selector, inherit):
    """Full turnover, two first-parent and two partner assignments per selected agent."""
    keep = len(population) // 2
    order = list(range(len(population)))
    stream(seed, "013", "ties", generation).shuffle(order)
    if selector == "random":
        selected = order[:keep]
    else:
        mode = "quality_diversity" if selector == "niche" else selector
        selected = evolution.SELECTORS[mode](population, order, keep)
    # Randomize assignment to birth slots independently of parental rank.
    stream(seed, "013", "pairing", generation).shuffle(selected)
    children, births = [], []
    for slot in range(len(population)):
        first = population[selected[slot % keep]]
        second = population[selected[(slot + 1 + slot // keep) % keep]]
        child, mutation, copied = evolution._offspring(
            first["brain"], second["brain"],
            stream(seed, "013", "birth", generation, slot), inherit)
        uid = f"g{generation}.{slot}"
        children.append(_resident(uid, child))
        births.append(dict(actor=uid, parent=first["id"], partner=second["id"],
                           generation=generation, kind=child["kind"], mutation=mutation,
                           inherited=copied, genome=child["genome"].copy()))
    return children, births


def _panel(population, queries):
    """Per-query forecasts from frozen, detached controller state, with no feedback."""
    predictions = []
    for p in population:
        b = p["brain"]
        if b["kind"] == "random":
            # Advance only a private random stream so each query gets a new draw.
            shadow = b.copy()
            row = [entities.predict(shadow, x, a) for x, a in queries]
        else:
            row = [entities.predict(dict(b, memory=[]), x, a) for x, a in queries]
        predictions.append(row)
    return predictions


def _accuracy(predictions, targets, count=None):
    size = len(targets) if count is None else count
    return fsum(row[i] == targets[i] for row in predictions for i in range(size)) / (
        len(predictions) * size)


def _pair(design, seed, selector, inherit, final_only=False):
    """Train through the last birth, then fork exactly the same population twice."""
    people = [_resident(f["id"], entities.make(f["kind"], f["seed"], _SIZE))
              for f in design["founders"]]
    history, births = [], []
    for g, tape in enumerate(design["tapes"][:-1]):
        examples = [(x, a, _target(design, "stationary", x, a)) for x, a in tape]
        history.append(_advance(people, examples, g))
        if selector != "learning":
            copy_now = inherit or (final_only and g == _GENERATIONS - 2)
            people, born = _replace(people, seed, g + 1, selector, copy_now)
            births.extend(born)
    final = design["tapes"][-1]
    pre = _panel(people, final)
    for regime in _REGIMES:
        population = deepcopy(people)
        examples = [(x, a, _target(design, regime, x, a)) for x, a in final]
        records = history + [_advance(population, examples, _GENERATIONS - 1)]
        targets = [y for _, _, y in examples]
        seen = _panel(population, final)
        # Only now, after all selection and learning, score never-trained pairs.
        test = design["held_out_queries"]
        predictions = _panel(population, test)
        truth = [_target(design, regime, x, a) for x, a in test]
        yield dict(
            selector=selector, inherit=inherit, regime=regime,
            held_out=_accuracy(predictions, truth), seen=_accuracy(seen, targets),
            delayed_seen=_accuracy(seen, targets, 6), pre_seen=_accuracy(pre, targets),
            diversity=records[-1]["diversity"], age=records[-1]["age"],
            actions=sum(r["actions"] for r in records), steps=sum(r["steps"] for r in records),
            transfers=sum(event["inherited"] for event in births),
            births=births, history=records, held_out_predictions=predictions,
            held_out_targets=truth)


def inheritance(seed):
    """Return one paired seed, with the shifted objective contrast as primary."""
    design = _design(seed)
    treatments = [("learning", False)] + [(s, i) for s in _SELECTORS for i in (False, True)]
    arms = [arm for selector, inherit in treatments
            for arm in _pair(design, seed, selector, inherit)]
    last_copy = list(_pair(design, seed, "objective", False, final_only=True))
    metrics = {}
    for arm in arms:
        name = arm["regime"] + "_" + arm["selector"]
        if arm["selector"] != "learning":
            name += "_on" if arm["inherit"] else "_off"
        for key in ("held_out", "seen", "delayed_seen", "pre_seen", "diversity",
                    "transfers", "steps"):
            metrics[name + "_" + key] = arm[key]
    for regime, copy_arm in zip(_REGIMES, last_copy):
        fresh = next(arm for arm in arms if arm["regime"] == regime and
                     arm["selector"] == "objective" and not arm["inherit"])
        for birth, copied in zip(fresh["births"], copy_arm["births"]):
            if dict(copied, inherited=False) != birth:
                raise RuntimeError("Last-copy control changed ancestry or genome")
        copy_arm["inherit"] = "final_birth_only"
        metrics[f"{regime}_last_copy_transfers"] = copy_arm["transfers"]
        for key in ("held_out", "delayed_seen", "pre_seen"):
            metrics[f"{regime}_last_copy_{key}"] = copy_arm[key] - fresh[key]
        for outcome in ("held_out", "delayed_seen", "diversity"):
            for state in ("off", "on"):
                suffix = f"_{state}_{outcome}"
                metrics[f"{regime}_objective_minus_random" + suffix] = (
                    metrics[regime + "_objective" + suffix] - metrics[regime + "_random" + suffix])
            metrics[f"{regime}_inheritance_{outcome}"] = (
                metrics[f"{regime}_objective_on_{outcome}"] -
                metrics[f"{regime}_objective_off_{outcome}"])
    metrics["effect"] = metrics["shifted_inheritance_held_out"]
    return dict(
        description="Objective selection with inherited experience minus fresh initialization "
                    "on six globally held-out pairs after a hidden law shift.",
        caveat="Full replacement matches ages across selectors. Learning alone retains older "
               "agents. Forced prompts match exposure, while computation and ancestry can differ.",
        metrics=metrics, details=dict(design, arms=arms, last_copy=last_copy))
