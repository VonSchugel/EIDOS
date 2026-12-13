"""Bounded, synchronous population selection. No controller executes host code."""
from math import fsum

from collections import defaultdict
from math import exp

from . import entities


def quality(agent):
    """Smoothed predictive competence with a bounded resource contribution."""
    accuracy = (1 + agent["correct"]) / (2 + agent["age"])
    energy = agent["energy"]
    return 0.9 * accuracy + 0.1 * energy / (energy + 16)


def niche(agent):
    b = agent["brain"]
    dominant = max(range(3), key=agent["counts"].__getitem__)
    depth_bin = int(b["kind"] == "latent" and b["depth"] >= 4)
    return b["kind"], dominant, depth_bin


def _objective(population, order, keep):
    return sorted(order, key=lambda i: quality(population[i]), reverse=True)[:keep]


def _novelty(population, order, keep):
    def distribution(agent):
        counts = agent["counts"]
        total = sum(counts)
        return [x / total for x in counts] if total else [1/3] * 3

    profiles = [distribution(a) for a in population]

    def distance(i, j):
        return fsum(abs(x - y) for x, y in zip(profiles[i], profiles[j])) / 2

    def novelty(i):
        nearest = sorted(distance(i, j) for j in order if i != j)[:3]
        return fsum(nearest) / len(nearest)

    return sorted(order, key=novelty, reverse=True)[:keep]


def _quality_diversity(population, order, keep):
    groups = defaultdict(list)
    for i in _objective(population, order, len(order)):
        groups[niche(population[i])].append(i)
    # First admit each niche's best available member, then the runners-up.
    ranked = [i for members in groups.values() for i in members]
    ranks = {i: rank for members in groups.values() for rank, i in enumerate(members)}
    return sorted(ranked, key=lambda i: (ranks[i], -quality(population[i])))[:keep]


SELECTORS = {
    "objective": _objective,
    "novelty": _novelty,
    "quality_diversity": _quality_diversity,
}


def _offspring(first, second, rng, inherit):
    g, other = first["genome"], second["genome"]
    # Genome recombination is independent of any learned parameters.
    traits = {k: rng.choice((g[k], other[k])) for k in ("depth", "adaptive", "policy")}
    traits["kind"] = g["kind"]
    rate = (g["rate"] + other["rate"]) * 0.5
    rate = max(0.05, min(0.9, rate * exp(rng.uniform(-0.25, 0.25))))
    mutation = rng.choice(("kind", "depth", "adaptive", "policy"))
    if mutation == "depth":
        d = traits["depth"]
        traits["depth"] = rng.choice([k for k in (d - 1, d + 1)
                                      if 1 <= k <= entities.MAX_DEPTH])
    elif mutation == "adaptive":
        traits["adaptive"] = not traits["adaptive"]
    else:
        choices = entities.KINDS if mutation == "kind" else entities.POLICIES
        traits[mutation] = rng.choice([k for k in choices if k != traits[mutation]])
    child = entities.make(seed=rng.randrange(2**31), n=first["n"], **traits)
    child["genome"]["rate"] = rate
    child["objective"] = first["objective"]
    inherited = bool(inherit and entities.teach(first, child))
    return child, mutation, inherited


def evolve(population, mode, rng, tick, inherit=False, assortative=False):
    """Replace the lower half of a world's population, retaining slot resources."""
    if mode == "off":
        return []
    if mode not in SELECTORS or type(inherit) is not bool:
        raise ValueError("Invalid selection mode or inheritance switch")
    size = len(population)
    if size < 2:
        return []
    if len({(a["world"], a["brain"]["n"]) for a in population}) != 1:
        raise ValueError("Select residents of exactly one world at a time")
    order = list(range(size))
    rng.shuffle(order)
    keep = (size + 1) // 2
    chosen = SELECTORS[mode](population, order, keep)
    if (len(chosen) != keep or len(set(chosen)) != keep or
            any(type(i) is not int or i < 0 or i >= size for i in chosen)):
        raise ValueError("Selector returned invalid survivor indices")
    events = []
    survivors = [population[i] for i in chosen]
    for i, old in enumerate(population):
        if i in chosen:
            continue
        if assortative:
            first = rng.choice(survivors)
            group = [a for a in survivors if a is not first and
                     a["brain"]["kind"] == first["brain"]["kind"]]
            second = rng.choice(group) if group else first
        elif keep == 1:
            first = second = survivors[0]
        else:
            first, second = rng.sample(survivors, 2)
        brain, mutation, inherited = _offspring(first["brain"], second["brain"], rng, inherit)
        world = old["world"]
        uid = f"{world}.b{tick}.{i}"
        generation = max(first["generation"], second["generation"]) + 1
        partner = second["id"] if second is not first else None
        child = dict(id=uid, world=world, brain=brain, energy=old["energy"],
                     correct=0, age=0, generation=generation, parent=first["id"],
                     obs=old["obs"], action=0, prediction=0, signal=None, counts=[0, 0, 0])
        # Mutate the slot in place even if population is a filtered list.
        events.append(dict(type="death", actor=old["id"], world=world,
                           generation=old["generation"], kind=old["brain"]["kind"],
                           parent=old["parent"], age=old["age"], correct=old["correct"]))
        old.clear()
        old.update(child)
        events.append(dict(type="birth", actor=uid, world=world, parent=first["id"],
                           partner=partner, generation=generation, inherited=inherited,
                           kind=brain["kind"], mutation=mutation, mode=mode,
                           genome=brain["genome"].copy()))
    return events
