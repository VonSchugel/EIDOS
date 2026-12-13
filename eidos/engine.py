"""Deterministic simulation kernel. No storage or display dependencies."""
import copy
import hashlib
import json
from . import entities, evolution
from .config import default_config, validate, MAX_TICKS, integer, keys, require
from .meta import MetaEnvironment
from .worlds import stream, materialize, Move, DYNAMICS, describe


def canonical(value):
    return json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":"))


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


class Engine:
    def __init__(self, config):
        self.config = validate(config)
        self.meta = MetaEnvironment(self.config["channels"])
        self.tick = self.hits = self.trials = self.compute = 0
        self.population, self.events, self.observers = [], [], []
        self.worlds = {}
        seed = self.config["seed"]
        for spec in self.config["worlds"]:
            name, n = spec["id"], spec["size"]
            self.worlds[name] = materialize(spec, seed)
            for i, kind in enumerate(spec["entities"]):
                rng = stream(seed, "initial", name, i)
                brain = entities.make(kind, rng.randrange(2**31), n, spec["depth"],
                                      spec["adaptive"], spec["policy"])
                brain["objective"] = spec["objective"]
                self.population.append(dict(id=f"{name}:{i}", world=name, brain=brain,
                    energy=spec["energy"], correct=0, age=0, generation=0, parent=None,
                    obs=spec["labels"][rng.randrange(n)], action=0, prediction=0,
                    signal=None, counts=[0, 0, 0]))

    def residents(self, world):
        return [a for a in self.population if a["world"] == world]

    def emit(self, event_type, world, **fields):
        self.events.append(dict(type=event_type, world=world, tick=self.tick, **fields))

    def snapshot(self):
        return copy.deepcopy(dict(config=self.config, tick=self.tick, worlds=self.worlds,
                                  population=self.population, trials=self.trials,
                                  hits=self.hits, compute=self.compute))

    @classmethod
    def restore(cls, snapshot):
        """For trusted in-process or checksum-verified archive records only."""
        engine = cls(snapshot["config"])
        for name in ("tick", "worlds", "population", "trials", "hits", "compute"):
            setattr(engine, name, copy.deepcopy(snapshot[name]))
        return engine

    def intervene(self, changes):
        """Boundary interventions never silently change the recorded root spec."""
        keys(changes, ("world", "law", "stock", "recharge", "learning", "noise"))
        self.events = []
        if changes:
            require("world" in changes and type(changes["world"]) is str and
                    changes["world"] in self.worlds, "Select a valid world")
            name = changes["world"]
            w = self.worlds[name]
            require(w["mutable"], "World is immutable")
            for k, v in changes.items():
                if k == "noise":
                    require(type(v) in (int, float) and 0 <= v <= 1, "Invalid noise")
                elif k == "learning":
                    require(type(v) is bool, "Invalid learning switch")
                elif k != "world":
                    integer(v, k, 0, 255 if k == "law" else 4096)
            for k, v in sorted(changes.items()):
                if k != "world":
                    self.emit("intervention", name, field=k, before=w[k], **{k: v})
                    w[k] = v
        return self.events

    def _decisions(self, w, people):
        name, seed = w["id"], self.config["seed"]
        labels = w["labels"]
        dynamics = DYNAMICS[w["kind"]]
        rng = stream(seed, "ration", name, self.tick)
        rng.shuffle(people)
        for a in people:
            if a["energy"] == 0 and w["stock"]:
                w["stock"] -= 1
                a["energy"] = 1
                self.emit("grant", name, actor=a["id"], value=1)
        if w["mixed"]:
            # Ring broadcast of the last action to the next shuffled partner.
            for i, a in enumerate(people):
                b = people[i-1]
                if b is not a and a["signal"] is None and b["age"]:
                    a["signal"] = b["action"] % w["size"]
                    self.emit("message", name, actor=b["id"], recipient=a["id"], value=a["signal"])
        batch = []
        for a in people:
            if not a["energy"]:
                self.emit("idle", name, actor=a["id"])
                continue
            brain, obs = a["brain"], a["obs"]
            # The identifier salts the stream but is never a sensory input.
            policy_rng = stream(seed, "choose", name, self.tick, a["id"])
            action, predicted = entities.decide(brain, obs, a["signal"], policy_rng)
            integer(action, "action", 0, 2)
            integer(predicted, "prediction", 0, w["size"]-1)
            integer(brain["steps"], "computation", 1, 16)
            self.compute += brain["steps"]
            move = Move(a["id"], labels.index(obs), action)
            env_rng = stream(seed, "transition", name, self.tick, a["id"])
            raw = dynamics.move(w, move, env_rng)
            integer(raw, "successor", 0, w["size"]-1)
            if w["noise"] and env_rng.random() < w["noise"]:
                raw = env_rng.randrange(w["size"])
            batch.append((a, move, predicted, labels[raw]))
        # All actions have read the pre-transition world. Commit the batch.
        for a, m, predicted, target in batch:
            obs, brain = a["obs"], a["brain"]
            hit = predicted == target
            if w["learning"]:
                entities.learn(brain, obs, m.action, target)
            payout = int(hit and w["stock"] > 0)
            w["stock"] -= payout
            a["energy"] += payout - 1
            a["counts"][m.action] += 1
            a.update(action=m.action, prediction=predicted, obs=target,
                     age=a["age"] + 1, correct=a["correct"] + int(hit))
            self.trials += 1
            self.hits += int(hit)
            self.emit("action", name, actor=a["id"], obs=obs, action=m.action, target=target,
                      prediction=predicted, correct=hit, steps=brain["steps"],
                      energy=a["energy"], payout=payout, signal=a["signal"])
        dynamics.settle(w, [item[1] for item in batch], stream(seed, "settle", name, self.tick),
                        lambda kind, **fields: self.emit(kind, name, **fields))

    def step(self):
        require(self.tick < MAX_TICKS, "Tick quota reached. Start a new run.")
        self.tick += 1
        self.compute = 0
        self.events = []
        for a in self.population:
            a["signal"] = None
        for spec in self.config["worlds"]:
            w = self.worlds[spec["id"]]
            if w["drift"]:
                rng = stream(self.config["seed"], "drift", w["id"], self.tick)
                if rng.random() < w["drift"]:
                    law = w["law"] ^ (1 << rng.randrange(8))
                    self.emit("drift", w["id"], before=w["law"], law=law)
                    w["law"] = law
            for change in w["schedule"]:
                if change["tick"] == self.tick:
                    self.emit("law", w["id"], before=w["law"], law=change["law"])
                    w["law"] = change["law"]
        active = self.meta.deliver(self)
        ev = self.config["evolution"]
        for spec in self.config["worlds"]:
            name = spec["id"]
            if name not in active:
                self.emit("clock_hold", name)
                continue
            w = self.worlds[name]
            w["stock"] = min(4096, w["stock"] + w["recharge"])
            self._decisions(w, self.residents(name))
            if ev["mode"] != "off" and self.tick % ev["interval"] == 0:
                people = self.residents(name)
                positions = [i for i, a in enumerate(self.population) if a["world"] == name]
                events = evolution.evolve(people, ev["mode"],
                    stream(self.config["seed"], "selection", name, self.tick), self.tick, ev["inherit"],
                    ev["assortative"])
                require(len(people) == len(positions), "Selection changed the slot count")
                for i, agent in zip(positions, people):
                    self.population[i] = agent
                for event in events:
                    self.events.append(dict(event, tick=self.tick, world=name))
        for observer in self.observers:
            observer(self.metrics(), copy.deepcopy(self.events))
        return self.events

    def metrics(self):
        return dict(tick=self.tick, accuracy=self.hits / self.trials if self.trials else 0,
                    energy=sum(a["energy"] for a in self.population),
                    diversity=len({a["brain"]["kind"] for a in self.population}),
                    compute=self.compute, trials=self.trials, hits=self.hits)

    def public(self):
        return dict(tick=self.tick, limit=MAX_TICKS, config=self.config,
                    worlds=[describe(self.worlds[s["id"]], self.residents(s["id"]))
                            for s in self.config["worlds"]], population=self.population)
