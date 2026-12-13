"""Bounded online predictors. A brain is a checkpointable, JSON-only value."""
from math import fsum

from copy import deepcopy
from functools import lru_cache
from math import log, tanh
from random import Random


KINDS = ("random", "fsm", "table", "latent")
POLICIES = ("random", "passive", "novelty", "progress", "information")
# A controlled data collection protocol. Keep out of the mutation pool.
CONFIGURED_POLICIES = POLICIES + ("survey",)
MAX_DEPTH = 16
_ACTIONS = range(3)
_BETA = 0.74
_TOLERANCE = 0.11
OBJECTIVES = {
    "squared": lambda target, value: target - value,
    "huber": lambda target, value: max(-1.0, min(1.0, target - value)),
}


def _integer(value, low, high, label):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{label} must be an integer in [{low}, {high}]")


def make(kind, seed, n, depth=3, adaptive=True, policy="random"):
    """Construct a fresh individual. No sensory experience is encoded in its genome."""
    if kind not in ARCHITECTURES or policy not in CONFIGURED_POLICIES:
        raise ValueError("Unknown architecture or exploration policy")
    if type(seed) is not int or type(adaptive) is not bool:
        raise ValueError("Expected an integer seed and boolean adaptive flag")
    _integer(n, 2, 64, "observation count")
    _integer(depth, 1, MAX_DEPTH, "depth")
    genome = dict(kind=kind, seed=seed, depth=depth, adaptive=adaptive,
                  policy=policy, rate=0.5)
    b = dict(kind=kind, n=n, depth=depth, adaptive=adaptive, policy=policy,
             genome=genome, latent=[], trajectory=[], steps=0, memory=[],
             forecast=[], state=seed % 2**32,
             evidence={}, prediction=None, objective="squared")
    ARCHITECTURES[kind].init(b)
    return b


def parameter_count(brain):
    """Trainable neural scalars or current number of nonzero transition counts."""
    return ARCHITECTURES[brain["kind"]].parameter_count(brain)


@lru_cache(maxsize=63)
def _codes(n):
    """Distinct fixed targets. The first d are Walsh rows, the rest are masked."""
    d = 8 if n <= 8 else 16

    def sign(label, column):
        bits = bin((label % d) & column).count("1")
        if label & d and column & 3 == 3:
            bits += 1
        if label & (2 * d) and column & 12 == 12:
            bits += 1
        return -1.0 if bits % 2 else 1.0

    return tuple(tuple(sign(i, j) for j in range(d)) for i in range(n))


def codebook(n):
    """Immutable code vectors, indexed by the public sensory label."""
    _integer(n, 2, 64, "observation count")
    return _codes(n)


@lru_cache(maxsize=256)
def _harmonic(k):
    # H_k = digamma(k+1) + Euler's constant. Avoid an age-dependent loop.
    if k <= 64:
        return fsum(1 / i for i in range(1, k + 1))
    return log(k) + 0.5772156649015329 + 0.5/k - 1/(12*k*k) + 1/(120*k**4)


def information_gain(n, votes):
    """I(next observation; transition probabilities) under Dirichlet(1,...,1)."""
    total = n + sum(votes.values())

    def contribution(a):
        p = a / total
        return p * (_harmonic(a) - log(p))

    unseen = (n - len(votes)) * contribution(1)
    # Preserve bitwise tie-breaking after canonical JSON reorders object keys.
    return max(0.0, unseen + fsum(contribution(x + 1) for x in sorted(votes.values()))
               - _harmonic(total))


def _key(obs, action):
    # String keys give identical behavior after JSON round trips.
    return str(obs * 3 + action)


def _refine(b, obs):
    """A shared recurrent cell, independent of the environmental clock."""
    limit = b["depth"]
    minimum = b.get("min_depth", 1)
    _integer(limit, 1, MAX_DEPTH, "depth")
    _integer(minimum, 1, limit, "min_depth")
    z = _codes(b["n"])[obs]
    d = len(z)
    memory = b["memory"] or [0.0] * d
    drive = [g * x + 0.1 * m for g, x, m in zip(b["gain"], z, memory)]
    h = [0.0] * d
    trajectory = []
    for k in range(limit):
        previous = h
        h = [tanh(x + _BETA * previous[j - 1]) for j, x in enumerate(drive)]
        trajectory.append(h)
        residual = fsum((x - y)**2 for x, y in zip(h, previous)) / d
        if b["adaptive"] and k + 1 >= minimum and residual <= _TOLERANCE**2:
            break
    b.update(latent=h, steps=len(trajectory), trajectory=trajectory)


def _prepare(b, obs):
    _integer(obs, 0, b["n"] - 1, "observation")
    ARCHITECTURES[b["kind"]].prepare(b, obs)
    _integer(b["steps"], 1, b["depth"], "internal steps")


def _choose(b, obs, signal, rng):
    policy = b["policy"]
    if policy == "passive":
        return 0
    if policy == "survey":
        # First trace a spanning cycle, then cover each remaining operation.
        # Access only local visits. Imported hints never suppress a probe.
        seen = b["evidence"]
        for action in _ACTIONS:
            if any(_key(x, action) not in seen for x in range(b["n"])):
                return action if _key(obs, action) not in seen else 0
        return rng.randrange(3)
    if signal is not None:
        # An experimental intervention. This is a programmed interpretation.
        return signal % 3
    if policy == "random":
        return rng.randrange(3)

    def score(a):
        row = b["evidence"].get(_key(obs, a), {})
        if policy == "information":
            return information_gain(b["n"], row.get("votes", {}))
        novelty = 1 / (1 + row.get("visits", 0))
        if policy == "progress":
            return novelty + max(0.0, row.get("slow", 0.0) - row.get("fast", 0.0))
        return novelty

    scores = [score(a) for a in _ACTIONS]
    best = max(scores)
    ties = [a for a in _ACTIONS if scores[a] == best]
    if b["kind"] == "latent":
        # The last refined state breaks ties without extra transition rollouts.
        return max(ties, key=b["latent"].__getitem__)
    return rng.choice(ties)


def _forecast(b, obs, action):
    prediction = ARCHITECTURES[b["kind"]].forecast(b, obs, action)
    _integer(prediction, 0, b["n"] - 1, "prediction")
    b["prediction"] = prediction
    return prediction


def predict(brain, obs, action):
    """Force one action and advance transient memory. Does not train the model."""
    _integer(action, 0, 2, "action")
    _prepare(brain, obs)
    return _forecast(brain, obs, action)


def decide(brain, obs, signal, rng):
    """Refine once, select one permitted action and forecast the next observation."""
    if signal is not None:
        _integer(signal, 0, brain["n"] - 1, "signal")
    _prepare(brain, obs)
    action = ARCHITECTURES[brain["kind"]].choose(brain, obs, signal, rng)
    _integer(action, 0, 2, "action")
    return action, _forecast(brain, obs, action)


def _fit_latent(b, obs, action, target):
    codes = _codes(b["n"])
    h = b["latent"]
    d = len(h)
    derivative = OBJECTIVES[b["objective"]]
    error = [derivative(y, p) for y, p in zip(codes[target], b["forecast"])]
    weights = b["weights"][action]
    rate = b["genome"]["rate"] / d
    # Reverse-mode gradients conditional on the realized halting time.
    grad = [0.0] * d
    for row, delta in zip(weights, error):
        for j, x in enumerate(h):
            grad[j] += row[j] * delta
            row[j] = min(2.0, max(-2.0, row[j] + rate * delta * x))
    gain = b["gain"]
    total = [0.0] * d
    for state in reversed(b["trajectory"]):
        pre = [v * (1 - x * x) for v, x in zip(grad, state)]
        total = [value + dv for value, dv in zip(total, pre)]
        grad = [_BETA * pre[(j + 1) % d] for j in range(d)]
    for j, z in enumerate(codes[obs]):
        gain[j] = min(1.35, max(0.65, gain[j] + rate * total[j] * z))


def learn(brain, obs, action, target):
    """One online update after predict/decide. Previous environmental steps detach."""
    _integer(obs, 0, brain["n"] - 1, "observation")
    _integer(action, 0, 2, "action")
    _integer(target, 0, brain["n"] - 1, "target")
    model = ARCHITECTURES[brain["kind"]]
    model.learn(brain, obs, action, target)
    if model.needs_counts or brain["policy"] in ("novelty", "progress", "information", "survey"):
        row = brain["evidence"].setdefault(
            _key(obs, action), dict(votes={}, visits=0, slow=1.0, fast=1.0))
        votes = row["votes"]
        votes[str(target)] = votes.get(str(target), 0) + 1
        row["visits"] += 1
        miss = float(target != brain["prediction"])
        row["slow"] += 0.06 * (miss - row["slow"])
        row["fast"] += 0.35 * (miss - row["fast"])


def clone_genome(source_brain, seed):
    """Heritable traits with a fresh initializer, no transient or learned state."""
    g = source_brain["genome"]
    b = make(g["kind"], seed, source_brain["n"], g["depth"], g["adaptive"], g["policy"])
    b["genome"]["rate"] = g["rate"]
    b["objective"] = source_brain["objective"]
    return b


def teach(source_brain, target_brain):
    """Copy predictive parameters across equal sensory alphabets. No relabeling."""
    source, target = source_brain, target_brain
    kind = source["kind"]
    if kind != target["kind"] or source["n"] != target["n"]:
        return False
    return ARCHITECTURES[kind].teach(source, target)


class Architecture:
    """Override for trusted host extensions. Never selected by path or expression."""

    needs_counts = False
    choose = staticmethod(_choose)

    def init(self, brain):
        pass

    def prepare(self, brain, obs):
        brain["steps"] = 1

    def forecast(self, brain, obs, action):
        raise NotImplementedError

    def learn(self, brain, obs, action, target):
        pass

    def teach(self, source, target):
        return False

    def parameter_count(self, brain):
        return 0


class RandomController(Architecture):
    def forecast(self, brain, obs, action):
        # Separate deterministic uniform-like baseline, without sharing action RNG.
        brain["state"] = (1664525 * brain["state"] + 1013904223) % (2**32)
        return (brain["state"] * brain["n"]) >> 32


class FiniteState(Architecture):
    def init(self, brain):
        brain["state"] %= 4

    def choose(self, brain, obs, signal, rng):
        if brain["policy"] == "random" and signal is None:
            return (obs + brain["state"]) % 3
        return _choose(brain, obs, signal, rng)

    def forecast(self, brain, obs, action):
        prediction = (obs + brain["state"] + action) % brain["n"]
        brain["state"] = (brain["state"] + obs + action + 1) % 4
        return prediction


class Table(Architecture):
    needs_counts = True

    def forecast(self, brain, obs, action):
        row = brain["evidence"].get(_key(obs, action), {})
        votes = row.get("votes", {})
        if votes:
            return int(max(votes, key=lambda i: (votes[i], -int(i))))
        # Cross-world guesses never count as local observations or training votes.
        return brain.get("alignment", {}).get(_key(obs, action), obs)

    def parameter_count(self, brain):
        return sum(len(row["votes"]) for row in brain["evidence"].values())

    def teach(self, source, target):
        target.pop("alignment", None)
        target["evidence"] = {
            key: dict(votes=row["votes"].copy(), visits=row["visits"], slow=1.0, fast=1.0)
            for key, row in source["evidence"].items()
        }
        return True


class Latent(Architecture):
    prepare = staticmethod(_refine)

    def init(self, brain):
        d = len(_codes(brain["n"])[0])
        rng = Random(brain["genome"]["seed"])
        brain["gain"] = [1.0] * d
        brain["weights"] = [[[rng.uniform(-0.05, 0.05) for _ in range(d)]
                             for _ in range(d)] for _ in _ACTIONS]

    def forecast(self, brain, obs, action):
        h = brain["latent"]
        codes = _codes(brain["n"])
        forecast = [fsum(w * x for w, x in zip(row, h))
                    for row in brain["weights"][action]]
        brain["forecast"] = forecast
        old = brain["memory"] or [0.0] * len(h)
        brain["memory"] = [0.6 * m + 0.4 * h[j - action] for j, m in enumerate(old)]
        return max(range(brain["n"]), key=lambda i: fsum(
            y * z for y, z in zip(forecast, codes[i])))

    def learn(self, brain, obs, action, target):
        if not brain["trajectory"]:
            raise ValueError("A latent forecast must precede learning")
        _fit_latent(brain, obs, action, target)

    def parameter_count(self, brain):
        d = len(brain["gain"])
        return 3 * d * d + d

    def teach(self, source, target):
        target["gain"] = source["gain"][:]
        target["weights"] = deepcopy(source["weights"])
        return True


ARCHITECTURES = dict(random=RandomController(), fsm=FiniteState(), table=Table(), latent=Latent())
