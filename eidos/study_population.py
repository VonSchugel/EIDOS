"""Paired protocols using exactly the event-generating simulation engine."""
from math import fsum
from collections import Counter
from itertools import combinations
from statistics import mean

from . import entities
from .config import default_config
from .worlds import DYNAMICS, Move, stream


def _panel(population, world):
    """Evaluate all residents on a common exhaustive transition panel without updating."""
    labels = world["labels"]
    dynamics = DYNAMICS[world["kind"]]
    queries = [(labels[x], a, labels[dynamics.move(world, Move("", x, a), None)])
               for x in range(len(labels)) for a in range(3)]
    scores = []
    for resident in population:
        brain = dict(resident["brain"], memory=[])
        scores.append(mean(entities.predict(brain, x, a) == y for x, a, y in queries))
    return mean(scores)


def selection(seed):
    from .engine import Engine

    cfg = default_config(seed)
    cfg["worlds"] = cfg["worlds"][:1]
    cfg["channels"] = []
    world = cfg["worlds"][0]
    world.update(entities=["fsm", "table", "latent", "random", "table", "latent"],
                 labels=stream(seed, "panel").sample(range(8), 8),
                 recharge=3, energy=24, stock=36)
    metrics, details = {}, {}
    for mode in ("off", "objective", "novelty", "quality_diversity", "inherited"):
        cfg["evolution"].update(
            mode="objective" if mode == "inherited" else mode,
            interval=24, inherit=mode == "inherited"
        )
        engine = Engine(cfg)
        history, births = [], []
        for i in range(5):
            correct, active = 0, 0
            for step in range(24):
                # Last window stops immediately before another selection boundary.
                if (i, step) == (4, 23):
                    break
                for e in engine.step():
                    if e["type"] == "action":
                        correct += int(e["correct"])
                        active += 1
                    if e["type"] == "birth":
                        births.append({k: e[k] for k in
                                       ("tick", "world", "actor", "parent", "generation", "kind")})
            kinds = Counter(p["brain"]["kind"] for p in engine.population)
            diversity = 1 - fsum((v / len(engine.population)) ** 2 for v in kinds.values())
            history.append({"active": active, "correct": correct, "kinds": dict(kinds),
                            "diversity": diversity, "panel": _panel(
                                engine.population, engine.worlds[world["id"]])})
        metrics[mode + "_panel"] = history[-1]["panel"]
        metrics[mode + "_diversity"] = history[-1]["diversity"]
        metrics[mode + "_births"] = len(births)
        metrics[mode + "_accuracy"] = sum(p["correct"] for p in history) / max(
            1, sum(p["active"] for p in history))
        metrics[mode + "_activity"] = sum(p["active"] for p in history) / (119 * 6)
        details[mode] = {"windows": history, "births": births}
    metrics["effect"] = metrics["objective_panel"] - metrics["off_panel"]
    return {
        "metrics": metrics,
        "description": "Objective selection minus learning alone on the final common, exhaustive prediction panel.",
        "caveat": "The panel overlaps training. Reproduction changes experience and age distributions. Diversity is by architecture.",
        "details": details,
    }


def influence(seed):
    from .engine import Engine

    cfg = default_config(seed)
    cfg["worlds"] = cfg["worlds"][:2]
    sender, target = cfg["worlds"]
    sender.update(size=7, entities=["table"])
    target.update(entities=["table", "fsm", "random"], energy=96)
    metrics, details = {}, {}
    for arm in ("isolated", "coupled", "partial"):
        mapping = list(range(7)) if arm != "partial" else [0, None, 2, None, 4, None, 6]
        cfg["channels"] = [] if arm == "isolated" else [
            {"source": sender["id"], "target": target["id"], "kind": "information",
             "period": 3, "map": mapping}]
        engine = Engine(cfg)
        trace, matches, between, correct = [], [], [], []
        previous = engine.population[0]["obs"]
        for tick in range(1, 97):
            events = engine.step()
            rows = [e for e in events if e["type"] == "action" and e["world"] == target["id"]]
            if len(rows) != 3:
                raise RuntimeError("Incomplete destination cohort in channel comparison")
            actions = [e["action"] for e in rows]
            correct.extend(int(e["correct"]) for e in rows)
            agreement = mean(x == y for x, y in combinations(actions, 2))
            if tick % 3 == 0:
                matches.append(agreement)
                trace.append({"tick": tick, "source": previous, "actions": actions,
                              "events": [e for e in events if e["type"] != "action"]})
            else:
                between.append(agreement)
            previous = engine.population[0]["obs"]
        metrics[arm + "_agreement"] = mean(matches)
        metrics[arm + "_between"] = mean(between)
        metrics[arm + "_accuracy"] = mean(correct)
        details[arm] = trace
    metrics["effect"] = metrics["coupled_agreement"] - metrics["isolated_agreement"]
    return {
        "metrics": metrics,
        "description": "Coupled minus isolated pairwise action agreement at scheduled transmission ticks.",
        "caveat": "Recipients implement the same signal-to-action rule. Synchrony is a positive control for influence.",
        "details": details,
    }
