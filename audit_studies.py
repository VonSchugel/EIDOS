"""Read-only, standard-library outcome checks for EIDOS stage two studies."""

import argparse
from collections import Counter
from contextlib import closing
import hashlib
import json
import math
from pathlib import Path
import random
import sqlite3
import statistics


def check(ok, message):
    if not ok:
        raise ValueError(message)


def index(x, n):
    return type(x) is int and 0 <= x < n


def permutation(values, n):
    return len(values) == n and all(index(x, n) for x in values) and len(set(values)) == n


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def equal(actual, expected, field):
    check(number(actual) and number(expected) and actual == expected,
          f"{field} mismatch, expected {expected}, got {actual}")


def score(guesses, truth):
    check(len(guesses) == len(truth) and len(truth), "wrong prediction count")
    return sum(a == b for a, b in zip(guesses, truth)) / len(truth)


def alignment(d, m):
    """Reconstruct each transfer directly from its saved partial injection."""
    n = 24
    check(d["size"] == n and len(d["cases"]) == 3, "invalid alignment panel")
    truth, op = d["truth"], d["source_operation"]
    actual, broken = d["evaluated_operation"], d["rewired_operation"]
    check(all(permutation(row, n) for row in (truth, op, actual, broken)), "bad permutation")
    check(all(actual[truth[x]] == truth[op[x]] for x in range(n)), "target mismatch")
    for side in ("source", "target"):
        check(len(d[side]) == n and all(len(row) == 2 for row in d[side]),
              "support must contain only two operations")
    for k, case in zip((0, 1, 3), d["cases"]):
        mapping, anchors = case["mapping"], case["anchors"]
        mapped = [i for i in mapping if i is not None]
        check(len(mapping) == n and len(mapped) == len(set(mapped))
              and all(index(i, n) for i in mapped), "invalid partial injection")
        check(len(anchors) == k and len({x for x, y in anchors}) == k
              and all(index(x, n) and mapping[x] == truth[x] == y for x, y in anchors),
              "incorrect alignment anchor")
        guesses, covered = list(range(n)), 0
        for x, y in enumerate(op):
            if mapping[x] is not None and mapping[y] is not None:
                guesses[mapping[x]] = mapping[y]
                covered += 1
        check(case["predictions"] == guesses, "transferred forecasts disagree with mapping")
        for key, expected in dict(coverage=len(mapped)/n, query_coverage=covered/n,
                                  match=score(mapping, truth)).items():
            equal(case[key], expected, key)
            equal(m[f"{key}_{k}"], expected, key)
        learned = score(guesses, actual)
        baseline = score(range(n), actual)
        for name, value in dict(learned=learned, lookup=baseline, raw=score(op, actual),
                                rewired=score(guesses, broken), oracle=1,
                                rewired_lookup=score(range(n), broken)).items():
            equal(case["scores"][name], value, name)
        for name, value in case["scores"].items():
            equal(m[f"{name}_{k}"], value, name)
        if k == 0:
            effect = learned - baseline
    equal(m["negative_effect"], m["rewired_0"] - m["rewired_lookup_0"], "negative effect")
    equal(m["specificity"], effect - m["negative_effect"], "specificity")
    equal(m["support_effect"], m["unrelated_support"] - m["lookup_0"], "support effect")
    for control in ("uniform", "symbolic"):
        equal(m["over_" + control], m["learned_0"] - m[control + "_0"], control)
    return effect, 3 * n


def composition(d, m):
    """Check every depth allocation, per-size work and observed endpoint score."""
    arms = ("adaptive", "fixed", "oracle", "shuffled", "cue_shuffle", "rewired", "untrained")
    sizes, lengths = (8, 16, 32), (2, 4, 6, 8)
    trials = d["trials"]
    expected = {(n, k, f): 6 for n in sizes for k in lengths for f in ("cycle", "affine")}
    check(Counter((t["size"], t["length"], t["family"]) for t in trials) == expected,
          "unbalanced composition cells")
    for t in trials:
        outputs, depths = t["answers"], t["depths"]
        check(set(depths) == set(arms) and set(outputs) == set(arms) | {"symbolic"}
              and all(index(v, t["size"]) for v in [t["target"], *outputs.values()]),
              "invalid composition answers")
        check(all(type(k) is int and 2 <= k <= 8 for k in depths.values())
              and depths["fixed"] == 5
              and all(depths[k] == t["length"] for k in ("oracle", "untrained", "rewired")),
              "invalid depth assignment")
    work = {w["size"]: w for w in d["work"]}
    check(set(work) == set(sizes) and len(d["work"]) == 3, "missing work panel")
    for n in sizes:
        costs = {a: [t["depths"][a] for t in trials if t["size"] == n] for a in arms}
        check(sorted(costs["adaptive"]) == sorted(costs["shuffled"]),
              "shuffled depth multiset changed")
        for arm, values in costs.items():
            check(sum(values) == 240 and work[n]["updates"][arm] == 240 and
                  work[n]["edge_slots"][arm] == 720 * n, f"{arm} work mismatch at size {n}")
    equal(m["step_budget"], 720, "step budget")
    equal(m["edge_slots"], 720 * sum(sizes), "edge slots")

    def accuracy(arm, panel):
        return sum(t["answers"][arm] == t["target"] for t in panel) / len(panel)

    for arm in arms + ("symbolic",):
        equal(m[arm], accuracy(arm, trials), arm)
    for key, subset in (
            ("long_large", [t for t in trials if t["length"] > 4 and t["size"] > 8]),
            ("affine", [t for t in trials if t["family"] == "affine"]),
            ("cycle", [t for t in trials if t["family"] == "cycle"])):
        for arm in ("adaptive", "fixed", "oracle"):
            equal(m[arm + "_" + key], accuracy(arm, subset), arm + " " + key)
    return accuracy("adaptive", trials) - accuracy("fixed", trials), len(trials)


def inheritance(d, m):
    """Check panel exclusion, inspect trajectories and rebuild all held-out scores."""
    tests = d["held_out_queries"]
    reserved = {tuple(pair) for pair in tests}
    space = {(x, a) for x in range(8) for a in range(3)}
    check(len(tests) == 6 and len(reserved) == 6 and reserved <= space
          and Counter(a for x, a in tests) == {0: 2, 1: 2, 2: 2}, "invalid held-out pairs")
    check(len(d["tapes"]) == 4 and all(len(tape) == 18 and
          {tuple(q) for q in tape} == space - reserved for tape in d["tapes"]),
          "training and held-out probes overlap or are incomplete")
    labels = d["labels"]
    check(permutation(labels, 8), "invalid input labels")
    regimes = ("stationary", "shifted")
    laws = [d["offsets"][r] for r in regimes]
    check(all(len(law) == len(set(law)) == 3 and all(index(b, 8) for b in law)
              for law in laws), "invalid group offsets")
    shifts = {(y - x) % 8 for x, y in zip(*laws)}
    check(len(shifts) == 1 and 0 not in shifts, "law did not shift uniformly")
    check(len(d["arms"]) == 14 and len(d["last_copy"]) == 2, "wrong treatment count")
    results = {}
    for arm in d["arms"] + d["last_copy"]:
        regime, mode, flag = arm["regime"], arm["selector"], arm["inherit"]
        key = regime, mode, flag
        check(key not in results and regime in regimes, "duplicate or unknown treatment")
        age = 72 if mode == "learning" else 18
        check(arm["age"] == age and arm["actions"] == 576 and len(arm["history"]) == 4,
              "unmatched exposure or age")
        cohort = {p["id"]: p["kind"] for p in d["founders"]}
        check(len(cohort) == 8, "invalid initial cohort")
        for g, window in enumerate(arm["history"]):
            if g and mode != "learning":
                births = [b for b in arm["births"] if b["generation"] == g]
                check(len(births) == 8 and all(b["parent"] in cohort and
                      b["partner"] in cohort and b["parent"] != b["partner"] for b in births),
                      "lineage reference mismatch")
                enabled = flag is True or (flag == "final_birth_only" and g == 3)
                for b in births:
                    compatible = b["kind"] == cohort[b["parent"]] in ("latent", "table")
                    check(b["inherited"] is (enabled and compatible), "wrong inheritance policy")
                cohort = {b["actor"]: b["kind"] for b in births}
            check(len(cohort) == 8 and set(cohort) == {p["id"] for p in window["residents"]}
                  and Counter(cohort.values()) == window["kinds"], "cohort identity mismatch")
            expected_age = 18 * (g+1) if mode == "learning" else 18
            check(window["actions"] == 144 and window["age"] == expected_age and
                  len(window["residents"]) == 8 and all(
                      p["age"] == expected_age and p["counts"] == [expected_age // 3] * 3
                      for p in window["residents"]), "resident age or action count mismatch")
        counts = arm["history"][-1]["kinds"].values()
        check(sum(counts) == 8, "invalid population")
        equal(arm["diversity"], 1 - math.fsum((v / 8)**2 for v in counts), "diversity")
        check(len(arm["births"]) == (0 if mode == "learning" else 24) and
              arm["transfers"] == sum(b["inherited"] for b in arm["births"]),
              "birth or transfer count mismatch")
        targets = [labels[(labels.index(x) + d["offsets"][regime][a]) % 8] for x, a in tests]
        rows = arm["held_out_predictions"]
        check(arm["held_out_targets"] == targets and len(rows) == 8
              and all(len(row) == 6 and all(index(y, 8) for y in row) for row in rows),
              "invalid held-out target or prediction shape")
        hits = sum(pred == ref for row in rows for pred, ref in zip(row, targets))
        equal(arm["held_out"], hits / 48, "held-out accuracy")
        results[key] = dict(arm, held_out=hits / 48)
    for r in regimes:
        for mode in ("learning", "random", "objective", "niche"):
            for flag in ((False,) if mode == "learning" else (False, True)):
                a = results[r, mode, flag]
                other = results["stationary" if r == "shifted" else "shifted", mode, flag]
                check(a["history"][:3] == other["history"][:3] and a["births"] == other["births"],
                      "law regimes diverged before the intervention")
                prefix = r + "_" + mode
                if mode != "learning":
                    prefix += "_on" if flag else "_off"
                for field in ("held_out", "seen", "pre_seen", "delayed_seen",
                              "diversity", "steps", "transfers"):
                    equal(m[prefix + "_" + field], a[field], prefix + " " + field)
        fresh, copied = results[r, "objective", False], results[r, "objective", "final_birth_only"]
        check(fresh["births"] == [dict(b, inherited=False) for b in copied["births"]]
              and fresh["history"][:3] == copied["history"][:3], "last-copy ancestry differs")
        for field in ("held_out", "delayed_seen", "pre_seen"):
            equal(m[r + "_last_copy_" + field], copied[field] - fresh[field], "last copy")
        for field in ("held_out", "delayed_seen", "diversity"):
            equal(m[r + "_inheritance_" + field],
                  results[r, "objective", True][field] - fresh[field], "inheritance contrast")
            for flag, suffix in ((False, "off"), (True, "on")):
                equal(m[f"{r}_objective_minus_random_{suffix}_{field}"],
                      results[r, "objective", flag][field] - results[r, "random", flag][field],
                      "selector contrast")
    effect = (results["shifted", "objective", True]["held_out"] -
              results["shifted", "objective", False]["held_out"])
    return effect, len(results) * 48


CHECKS = {"EXP-011": alignment, "EXP-012": composition, "EXP-013": inheritance}
METADATA = {"id", "source", "created", "eidos"}


def unique(pairs):
    obj = dict(pairs)
    check(len(obj) == len(pairs), "duplicate JSON field")
    return obj


def digest(record):
    data = {k: v for k, v in record.items() if k not in METADATA}
    encoded = json.dumps(data, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def primary_interval(effects):
    if len(effects) < 2:
        return None
    rng = random.Random(8128)
    samples = sorted(math.fsum(rng.choices(effects, k=len(effects))) / len(effects)
                     for _ in range(4000))
    return [samples[100], samples[3899]]


def _audit_protocol(db, code, summary):
    entries = summary["by_seed"]
    check(1 <= len(entries) <= 128 and summary["n"] == len(entries), "invalid run count")
    seeds = [e["seed"] for e in entries]
    check(all(index(s, 2**31) for s in seeds) and len(set(seeds)) == len(seeds),
          "repeated or invalid seed")
    expected = {e["seed"]: e for e in entries}
    # Ignore unrelated study rows and permit an identical repeated execution.
    marks = ",".join("?" for _ in seeds)
    query = f"SELECT seed,result FROM studies WHERE code=? AND seed IN ({marks})"
    checked, encountered, total = {}, set(), 0
    for seed, raw in db.execute(query, [code] + seeds):
        encountered.add(seed)
        if seed in checked:
            continue
        try:
            check(len(raw) <= 1024 * 1024, "oversize record")
            result = json.loads(raw, object_pairs_hook=unique)
            if digest(result) != expected[seed]["digest"]:
                continue
            check(result["code"] == code and result["seed"] == seed, "record index mismatch")
            m = result["metrics"]
            check(all(number(v) for v in m.values()), "nonfinite or nonnumeric metric")
            effect, count = CHECKS[code](result["details"], m)
            equal(m["effect"], effect, "primary contrast")
            equal(expected[seed]["effect"], effect, "reported seed effect")
            checked[seed] = dict(m, effect=effect)
            total += count
        except (KeyError, TypeError, ValueError, IndexError, OverflowError, AttributeError) as exc:
            raise ValueError(f"seed {seed}, {str(exc)[:200]}") from None
    for s in seeds:
        check(s in encountered, f"missing study for seed {s}")
        check(s in checked, f"digest mismatch for seed {s}")
    rows = [checked[s] for s in seeds]
    effects = [m["effect"] for m in rows]
    wins, ties = sum(x > 0 for x in effects), effects.count(0)
    equal(summary["wins"], wins, "wins")
    equal(summary["ties"], ties, "ties")
    avg = statistics.mean(effects)
    equal(summary["effect"], avg, "mean effect")
    equal(summary["median"], statistics.median(effects), "median effect")
    if len(rows) > 1:
        variance = math.fsum((x - avg)**2 for x in effects) / (len(rows) - 1)
        equal(summary["sd"], math.sqrt(variance), "standard deviation")
    else:
        check(summary["sd"] is None, "single observation has no sample deviation")
    check(summary["percentile95"] == primary_interval(effects), "primary interval mismatch")
    check(all(set(m) == set(summary["means"]) for m in rows), "metric fields differ")
    for name, value in summary["means"].items():
        equal(value, statistics.mean(m[name] for m in rows), "mean " + name)
    pairs = {
        "over_scrambled": ("learned_0", "scrambled_0"),
        "over_shuffled": ("adaptive", "shuffled"),
        "timing": ("adaptive", "cue_shuffle"),
        "long_large": ("adaptive_long_large", "fixed_long_large"),
        "oracle_room": ("oracle", "adaptive"),
        "learned_routing": ("oracle", "untrained"),
    }
    for key, values in summary["secondary"].items():
        left, right = pairs.get(key, (key, None))
        delta = [m[left] - (m[right] if right else 0) for m in rows]
        equal(values["mean"], statistics.mean(delta), "secondary " + key)
    return dict(seeds=len(rows), digests=len(rows), scored_cases=total, mean_effect=avg,
                wins=wins, ties=ties, losses=len(rows) - wins - ties)


def audit(database, report, codes=None):
    """Check a closed SQLite archive against a stage-two panel report."""
    path = Path(database).resolve(strict=True)
    for suffix in ("-wal", "-journal"):
        sidecar = Path(str(path) + suffix)
        check(not sidecar.exists() or not sidecar.stat().st_size,
              "use a closed archive with no pending journal")
    results = {}
    try:
        with Path(report).open(encoding="utf-8-sig") as src:
            raw = src.read(4 * 1024 * 1024 + 1)
        check(len(raw) <= 4 * 1024 * 1024, "oversize report")
        panels = json.loads(raw, object_pairs_hook=unique)["results"]
        selected = list(codes or [code for code in panels if code in CHECKS])
        check(selected and len(selected) == len(set(selected)) and
              set(selected) <= set(CHECKS) & set(panels), "missing or invalid protocol selection")
        uri = path.as_uri() + "?mode=ro&immutable=1"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("PRAGMA trusted_schema=OFF")
            for code in selected:
                try:
                    results[code] = _audit_protocol(db, code, panels[code])
                except (ValueError, TypeError, KeyError, IndexError, OverflowError,
                        AttributeError, RecursionError) as exc:
                    raise ValueError(f"{code}, {str(exc)[:250]}") from None
    except (KeyError, TypeError, OverflowError, RecursionError) as exc:
        raise ValueError(f"unreadable panel report, {str(exc)[:200]}") from None
    return dict(ok=True, verified_studies=sum(r["seeds"] for r in results.values()),
                results=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("codes", nargs="*", help="Optional subset such as EXP-012 EXP-013")
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.database, args.report, args.codes), indent=2))
    except (ValueError, OSError, sqlite3.Error) as exc:
        raise SystemExit(f"Study audit failed, {exc}") from None
