"""Independent, streaming checks for an EIDOS JSONL export. Standard library only."""

import argparse
import json
import math
from pathlib import Path


CHANNELS = {"information", "resource", "migration", "structural", "educational",
            "causal", "evolutionary", "hierarchical", "alignment"}
LOCAL = {"action", "grant", "message", "idle", "birth", "death",
         "construct", "deposit", "clock_hold"}
MAX_LINE = 1024 * 1024


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def integer(value, low, high, name):
    check(type(value) is int and low <= value <= high, f"{name} outside {low}..{high}")
    return value


def probability(value, name):
    check(type(value) in (float, int) and 0 <= value <= 1, f"invalid {name}")
    return value


def unique_keys(pairs):
    result = {}
    for k, v in pairs:
        check(k not in result, "duplicate JSON field")
        result[k] = v
    return result


def finite(number):
    value = float(number)
    check(math.isfinite(value), "nonfinite number")
    return value


def record(stream):
    raw = stream.readline(MAX_LINE + 1)
    check(raw, "incomplete export")
    check(len(raw) <= MAX_LINE, "record exceeds one MiB character limit")
    obj = json.loads(raw, object_pairs_hook=unique_keys, parse_constant=finite,
                     parse_float=finite)
    check(type(obj) is dict, "expected a JSON object")
    return obj


class Audit:
    def __init__(self, header, transitions):
        check(header["record"] == "run", "missing run header")
        self.run = integer(header["run"], 1, 2**63 - 1, "run")
        self.start = integer(header["start"], 0, 4096, "start")
        self.end = integer(header["tick"], self.start, 4096, "tick")
        self.branch = header["parent"] is not None
        self.changes = header["changes"]
        check(type(self.changes) is dict, "invalid intervention record")
        if self.branch:
            integer(header["parent"], 1, self.run - 1, "parent")
        else:
            check(self.start == 0 and not self.changes, "invalid root frame")
        self.transitions = transitions
        config = header["config"]
        check(config["seed"] == header["seed"], "seed mismatch")
        self.worlds, self.laws, self.noise, self.schedule = {}, {}, {}, {}
        self.population = 0
        check(1 <= len(config["worlds"]) <= 8, "invalid world count")
        for w in config["worlds"]:
            wid = w["id"]
            check(type(wid) is str and wid not in self.worlds, "invalid world ID")
            self.worlds[wid] = w
            self.population += integer(len(w["entities"]), 1, 32, "world population")
            n = integer(w["size"], 2, 64, "alphabet")
            check(all(type(i) is int for i in w["labels"]) and
                  sorted(w["labels"]) == list(range(n)), "invalid observation mapping")
            initial = header["initial_worlds"][wid]
            self.laws[wid] = integer(initial["law"], 0, 255, "initial law")
            self.noise[wid] = probability(initial["noise"], "initial noise")
            if not self.branch:
                check(initial["law"] == w["law"] and initial["noise"] == w["noise"],
                      "initial conditions differ from configuration")
            probability(w.get("drift", 0), "drift")
            for change in w["schedule"]:
                key = (integer(change["tick"], 1, 4096, "scheduled tick"), wid)
                check(key not in self.schedule, "duplicate scheduled change")
                self.schedule[key] = integer(change["law"], 0, 255, "scheduled law")
        check(self.population <= 64, "population limit exceeded")
        self.channels = {}
        check(len(config["channels"]) <= 32, "channel limit exceeded")
        for c in config["channels"]:
            s, t, kind = c["source"], c["target"], c["kind"]
            key = (s, t, kind)
            check(s in self.worlds and t in self.worlds and s != t and kind in CHANNELS
                  and key not in self.channels, "invalid channel declaration")
            integer(c["period"], 1, 4096, "channel period")
            self.channels[key] = c
        self.hits = self.trials = self.steps = self.crossings = self.checked = 0
        self.base_hits = self.base_trials = 0

    def boundary(self, events, metrics):
        # A branch records its parent's cumulative counters at the fork.
        if self.branch:
            self.trials = integer(metrics["trials"], 0, self.start * self.population,
                                  "inherited trials")
            self.hits = integer(metrics["hits"], 0, self.trials, "inherited hits")
            self.base_hits, self.base_trials = self.hits, self.trials
        remaining = set(self.changes) - {"world"}
        for event in events:
            field = event["field"]
            check(event["type"] == "intervention" and field in remaining and
                  field in {"noise", "law", "stock", "recharge", "learning"} and
                  event["world"] == self.changes["world"] and
                  event[field] == self.changes[field], "undeclared boundary intervention")
            remaining.remove(field)
            if field in ("law", "noise"):
                values = self.laws if field == "law" else self.noise
                check(values[event["world"]] == event[field], "boundary state mismatch")
        check(not remaining, "missing intervention")

    def channel(self, event, expected):
        key = event["source"], event["target"], event["type"]
        check(expected and key == expected.pop() and event["world"] == event["target"],
              "channel disallowed, out of order or off schedule")
        s, t, kind = key
        n = self.worlds[s]["size"]
        c = self.channels[key]
        check(type(event["applied"]) is bool, "missing channel outcome")
        if kind == "information":
            sent = integer(event["sent"], 0, n - 1, "transmitted symbol")
            size = self.worlds[t]["size"]
            mapped = c["map"][sent] if "map" in c else sent % size
            if mapped is not None:
                integer(event["value"], 0, size - 1, "received symbol")
            check(event["value"] == mapped and event["applied"] == (mapped is not None),
                  "information adapter mismatch")
        elif kind == "alignment":
            check(n == self.worlds[t]["size"] and 4 <= n <= 64, "alignment size mismatch")
            integer(event["removed"], 0, n*32, "removed hints")
            hints = event.get("hints", [])
            check(type(hints) is list and integer(event["value"], 0, n, "hint count")
                  == len(hints) and bool(hints) == event["applied"], "invalid hint count")
            if hints or "mapping" in event:
                mapped = event["mapping"]
                check(type(mapped) is list and len(mapped) == n, "invalid partial mapping")
                targets = [integer(x, 0, n-1, "mapped state") for x in mapped if x is not None]
                check(len(targets) == len(set(targets)), "mapping must be injective")
                seen = set()
                for hint in hints:
                    check(type(hint) is list and len(hint) == 2, "invalid hint")
                    x, y = [integer(v, 0, n-1, "hint endpoint") for v in hint]
                    check(x in targets and y in targets and x not in seen, "invalid hint endpoints")
                    seen.add(x)
        elif kind == "causal":
            before = integer(event["before"], 0, 255, "prior causal law")
            value = integer(event["value"], 0, 255, "causal law")
            check(event["applied"] and before == self.laws[t] and (value-before) % 256 < n,
                  "invalid causal law change")
            self.laws[t] = value
        self.crossings += 1

    def action(self, event):
        wid = event["world"]
        w = self.worlds[wid]
        n = w["size"]
        action = integer(event["action"], 0, 2, "action")
        obs = integer(event["obs"], 0, n-1, "observation")
        target = integer(event["target"], 0, n-1, "successor")
        prediction = integer(event["prediction"], 0, n-1, "prediction")
        if event["signal"] is not None:
            integer(event["signal"], 0, n-1, "signal")
        hit = prediction == target
        check(event["correct"] is hit, "incorrect hit flag")
        if self.transitions and w["kind"] == "algebraic" and not self.noise[wid]:
            raw = w["labels"].index(obs)
            if w["rules"]:
                successor = integer(w["rules"][raw][action], 0, n-1, "rule successor")
            else:
                offset = 1 + self.laws[wid] % (n-1)
                successor = (raw + (offset, -offset, -2 * raw)[action]) % n
            check(target == w["labels"][successor], "algebraic transition mismatch")
            self.checked += 1
        self.hits += int(hit)
        self.trials += 1
        return integer(event["steps"], 1, 16, "internal steps")

    def events(self, tick, events):
        expected = [key for key, c in self.channels.items() if tick % c["period"] == 0]
        expected.reverse()
        scheduled = {wid for wid in self.worlds if (tick, wid) in self.schedule}
        drifted, acted = set(), set()
        phase = compute = 0
        for event in events:
            wid, kind = event["world"], event["type"]
            if kind in ("drift", "law"):
                check(phase == 0 and event["before"] == self.laws[wid],
                      "invalid law history or order")
                law = integer(event["law"], 0, 255, "law")
                if kind == "law":
                    check(wid in scheduled and law == self.schedule[tick, wid],
                          "undeclared scheduled law")
                    scheduled.remove(wid)
                else:
                    changed = law ^ self.laws[wid]
                    check(self.worlds[wid].get("drift", 0) > 0 and wid not in drifted and
                          changed and changed & (changed - 1) == 0 and
                          ((tick, wid) not in self.schedule or wid in scheduled),
                          "invalid drift")
                    drifted.add(wid)
                self.laws[wid] = law
            elif kind in CHANNELS:
                check(phase < 2, "late channel attempt")
                phase = 1
                self.channel(event, expected)
            else:
                check(kind in LOCAL and "source" not in event, "unsupported local event")
                phase = 2
                if kind in ("idle", "action"):
                    actor = event["actor"]
                    check(type(actor) is str and actor and actor not in acted,
                          "duplicate or missing actor")
                    acted.add(actor)
                if kind == "action":
                    compute += self.action(event)
        check(len(acted) <= self.population, "too many actors this tick")
        check(not scheduled and all(w.get("drift", 0) != 1 or wid in drifted
                                    for wid, w in self.worlds.items()), "missing law change")
        check(not expected, "missing channel attempt")
        return compute

    def frame(self, tick, frame):
        metrics, events = frame["metrics"], frame["events"]
        check(frame["record"] == "frame" and type(events) is list, "expected frame")
        for item in (frame, metrics, *events):
            integer(item["tick"], tick, tick, "tick")
        for event in events:
            check(event["world"] in self.worlds, "unknown world")
        if tick == self.start:
            self.boundary(events, metrics)
            compute = (integer(metrics["compute"], 0, 16 * self.population,
                               "inherited compute") if self.branch and tick else 0)
        else:
            compute = self.events(tick, events)
            self.steps += compute
        integer(metrics["hits"], self.hits, self.hits, "hits")
        integer(metrics["trials"], self.trials, self.trials, "trials")
        integer(metrics["compute"], compute, compute, "compute")
        accuracy = self.hits / self.trials if self.trials else 0
        check(probability(metrics["accuracy"], "accuracy") == accuracy, "accuracy mismatch")

    def result(self):
        return dict(ok=True, run=self.run, start=self.start, tick=self.end,
                    frames=self.end - self.start + 1, inherited_trials=self.base_trials,
                    inherited_hits=self.base_hits, hits=self.hits, trials=self.trials,
                    actions_checked=self.trials - self.base_trials,
                    internal_steps=self.steps, channel_events=self.crossings,
                    algebraic_checked=self.checked)


def audit(stream, transitions=True):
    """Consume one JSONL stream. Reject on the first inconsistency."""
    line = 1
    try:
        state = Audit(record(stream), transitions)
        for tick in range(state.start, state.end + 1):
            line += 1
            state.frame(tick, record(stream))
        line += 1
        check(not stream.read(1), "unexpected trailing record")
        return state.result()
    except (ValueError, TypeError, IndexError, KeyError, RecursionError, OverflowError) as exc:
        raise ValueError(f"line {line}, {str(exc)[:200]}") from None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--skip-transitions", action="store_true",
                        help="omit noiseless algebraic successor checks")
    args = parser.parse_args()
    try:
        with args.path.open(encoding="utf-8-sig") as src:
            print(json.dumps(audit(src, not args.skip_transitions), indent=2))
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Audit failed on {exc}") from None
