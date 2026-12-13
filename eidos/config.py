"""Finite, closed-world configuration schema. Unknown keys are errors."""
import copy
import re
from .worlds import DYNAMICS
from .entities import ARCHITECTURES as KINDS, CONFIGURED_POLICIES as POLICIES, OBJECTIVES
from .evolution import SELECTORS
from .meta import HANDLERS as CHANNELS

MAX_TICKS = 4096


def default_config(seed=17):
    return {
        "seed": seed,
        "worlds": [
            dict(id=name, kind=kind, size=8, law=law,
                 entities=["fsm", "random", "table", "latent"],
                 depth=3, adaptive=True, policy="random", stock=40,
                 energy=32, recharge=3, noise=0)
            for name, kind, law in (("Cayley", "algebraic", 0), ("Nexus", "relational", 2),
                                    ("Lattice", "cellular", 110))
        ],
        "channels": [
            dict(source="Cayley", target="Nexus", kind="information", period=3),
            dict(source="Nexus", target="Lattice", kind="resource", period=5),
            dict(source="Lattice", target="Cayley", kind="information", period=7)
        ],
        "evolution": dict(mode="off", interval=32, inherit=False)
    }


def require(condition, message):
    if not condition:
        raise ValueError(message)


def integer(x, name, lo=0, hi=4096):
    require(type(x) is int and lo <= x <= hi, f"{name} must be an integer in {lo}..{hi}")
    return x


def keys(obj, allowed, required=()):
    require(type(obj) is dict, "Expected an object")
    extra = set(obj) - set(allowed)
    missing = set(required) - set(obj)
    require(not extra, f"Unknown fields {sorted(extra)}")
    require(not missing, f"Required fields {sorted(missing)}")


def sequence(x, name, maximum, minimum=0):
    require(type(x) is list and minimum <= len(x) <= maximum,
            f"{name} must be a list of length {minimum}..{maximum}")


def member(x, choices, name):
    require(type(x) is str and x in choices, f"Invalid {name}. Choose from {', '.join(choices)}")


def validate(config):
    keys(config, ("seed", "worlds", "channels", "evolution"), ("seed", "worlds"))
    integer(config["seed"], "seed", 0, 2147483647)
    cfg = copy.deepcopy(config)
    sequence(cfg["worlds"], "worlds", 8, 1)
    by_id = {}
    total = 0
    for w in cfg["worlds"]:
        defaults = dict(size=8, law=0, energy=32, stock=40, recharge=3, depth=3,
                        adaptive=True, policy="random", noise=0, mutable=True, rules=[],
                        boundary="wrap", initial=[], schedule=[], learning=True, period=1,
                        mixed=False, objective="squared", drift=0)
        required = ("id", "kind", "entities")
        keys(w, tuple(defaults) + required + ("labels",), required)
        for k, v in defaults.items():
            w.setdefault(k, v)
        name = w["id"]
        require(type(name) is str and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,23}", name),
                "Use a short ASCII world ID beginning with a letter")
        require(name not in by_id, "World IDs must be unique")
        by_id[name] = w
        member(w["kind"], DYNAMICS, "substrate")
        n = integer(w["size"], "size", 2, 64)
        if w["kind"] in ("logical", "causal"):
            require(n & (n-1) == 0, "Logical and causal sizes must be powers of two")
        integer(w["law"], "law", 0, 255)
        integer(w["depth"], "depth", 1, 16)
        integer(w["period"], "period", 1)
        for k in ("energy", "stock", "recharge"):
            integer(w[k], k)
        for k in ("adaptive", "mutable", "learning", "mixed"):
            require(type(w[k]) is bool, f"{k} must be boolean")
        require(type(w["noise"]) in (int, float) and 0 <= w["noise"] <= 1, "noise must be in [0,1]")
        member(w["policy"], POLICIES, "policy")
        member(w["objective"], OBJECTIVES, "objective")
        require(type(w["drift"]) in (int, float) and 0 <= w["drift"] <= 1, "drift must be in [0,1]")
        require(not w["drift"] or w["mutable"], "An immutable world cannot drift")
        member(w["boundary"], ("wrap", "fixed"), "boundary")
        require(w["boundary"] == "wrap" or w["kind"] == "cellular", "Fixed boundary requires cellular")
        sequence(w["entities"], "entities", 32, 1)
        for kind in w["entities"]:
            member(kind, KINDS, "entity")
        total += len(w["entities"])
        labels = w.setdefault("labels", list(range(n)))
        sequence(labels, "labels", n, n)
        require(all(type(i) is int for i in labels) and sorted(labels) == list(range(n)),
                "labels must permute 0..size-1")
        sequence(w["rules"], "rules", n)
        if w["rules"]:
            require(w["kind"] in ("algebraic", "relational", "constructive") and len(w["rules"]) == n,
                    "A custom transition table needs one row per state in a table-compatible world")
            for row in w["rules"]:
                sequence(row, "rule", 3, 3)
                for x in row:
                    integer(x, "successor", 0, n-1)
        sequence(w["initial"], "initial", n)
        if w["initial"]:
            require(w["kind"] == "cellular" and len(w["initial"]) == n, "Expected size cellular bits")
            for x in w["initial"]:
                integer(x, "bit", 0, 1)
        sequence(w["schedule"], "schedule", 64)
        last = 0
        for change in w["schedule"]:
            keys(change, ("tick", "law"), ("tick", "law"))
            require(w["mutable"], "An immutable world cannot schedule laws")
            last = integer(change["tick"], "schedule tick", last+1)
            integer(change["law"], "scheduled law", 0, 255)
    require(total <= 64, "Total population limit is 64")
    evo = cfg.setdefault("evolution", {})
    keys(evo, ("mode", "interval", "inherit", "assortative"))
    member(evo.setdefault("mode", "off"), ("off", *SELECTORS), "selection mode")
    integer(evo.setdefault("interval", 32), "interval", 2)
    require(type(evo.setdefault("inherit", False)) is bool, "inherit must be boolean")
    require(type(evo.setdefault("assortative", False)) is bool, "assortative must be boolean")
    channels = cfg.setdefault("channels", [])
    sequence(channels, "channels", 32)
    seen = set()
    parents = {}
    for c in channels:
        keys(c, ("source", "target", "kind", "period", "map"), ("source", "target", "kind"))
        member(c["source"], by_id, "source")
        member(c["target"], by_id, "target")
        member(c["kind"], CHANNELS, "channel")
        s, t, kind = c["source"], c["target"], c["kind"]
        require(s != t and (s, t, kind) not in seen, "Invalid or duplicate channel")
        seen.add((s, t, kind))
        integer(c.setdefault("period", 1), "channel period", 1)
        src, dst = by_id[s], by_id[t]
        if kind in ("migration", "educational", "evolutionary", "structural", "alignment"):
            require(src["size"] == dst["size"], f"{kind} requires equal alphabets")
        if kind == "alignment":
            require(src["size"] >= 4, "Alignment requires 4–64 symbols")
        if kind == "structural":
            require(src["kind"] in ("relational", "constructive") and dst["kind"] in
                    ("relational", "constructive"), "Structural copy requires graph worlds")
        if kind in ("structural", "causal"):
            require(dst["mutable"], "Channel requires a mutable target")
        if "map" in c:
            require(kind == "information", "Only information accepts a partial map")
            sequence(c["map"], "map", src["size"], src["size"])
            for item in c["map"]:
                if item is not None:
                    integer(item, "mapped symbol", 0, dst["size"]-1)
        if kind == "hierarchical":
            require(t not in parents, "At most one parent")
            parents[t] = s
            while s in parents:
                require(s != t, "Hierarchy must be acyclic")
                s = parents[s]
    return cfg
