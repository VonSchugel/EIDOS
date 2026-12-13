"""Small event-level experiments with explicit ablations and bounded training."""
from math import fsum
from collections import Counter, deque
from functools import lru_cache
from itertools import product
from math import log2
from statistics import mean

from .worlds import stream


def _greedy(row, rng, epsilon):
    if rng.random() < epsilon:
        return rng.randrange(len(row))
    best = max(row)
    return rng.choice([i for i, v in enumerate(row) if v == best])


def _policy(rows):
    return [max(range(len(row)), key=row.__getitem__) for row in rows]


def communication(seed):
    """A private cue, an arbitrary emission, and a receiver with no cue access."""
    k = 4
    cues = stream(seed, "cue")
    left = stream(seed, "sender")
    right = stream(seed, "receiver")
    sender = [[0.5] * k for _ in range(k)]
    receiver = [[0.5] * k for _ in range(k)]
    snapshots, successes = [], 0
    for t in range(3200):
        x = cues.randrange(k)
        m = _greedy(sender[x], left, 0.12)
        answer = _greedy(receiver[m], right, 0.12)
        reward = int(x == answer)
        for row, action in ((sender[x], m), (receiver[m], answer)):
            row[action] += 0.1 * (reward - row[action])
        successes += reward
        if (t + 1) % 400 == 0:
            snapshots.append({"tick": t + 1, "sender": _policy(sender),
                              "receiver": _policy(receiver), "accuracy": successes / 400})
            successes = 0

    encode, decode = _policy(sender), _policy(receiver)
    # Integrate over all ordered test-cue / donor-cue pairs. This intervention
    # preserves the trained message marginal exactly, without sampling variance.
    observed = [decode[encode[x]] for x in range(k)]
    true = mean(y == x for x, y in enumerate(observed))
    scrambled = mean(observed[j] == x for x in range(k) for j in range(k))
    listening = mean(observed[x] != observed[j] for x in range(k) for j in range(k))
    info = -fsum((c / k) * log2(c / k) for c in Counter(encode).values())
    persistence = mean(
        snapshots[-1][role][x] == s[role][x]
        for role in ("sender", "receiver") for x in range(k) for s in snapshots[-4:-1]
    )
    return {
        "metrics": {"live": true, "shuffled": scrambled, "effect": true - scrambled,
                    "listening": listening, "signal_bits": info, "stability": persistence,
                    "messages_used": len(set(encode)), "chance": 1 / k},
        "description": "Frozen pair accuracy minus accuracy under independent, marginal-matched messages.",
        "caveat": "Four cues and a shared reward permit a lookup convention. Listening measures changed responses, not semantics.",
        "details": {"snapshots": snapshots,
                    "test": [{"type": "signal", "cue": x, "message": encode[x],
                              "response": observed[x]} for x in range(k)]},
    }


def _payoff(a, b):
    return sum((0, 1, -1)[(x - y) % 3] for x, y in zip(a, b)) / len(a)


def _mixture(population):
    return [[sum(p[c] == a for p in population) / len(population) for a in range(3)]
            for c in range(4)]


def _value(population, other):
    return mean(_payoff(a, b) for a in population for b in other)


def _respond(population, other, rng):
    fitness = [_value([a], other) for a in population]
    parents = sorted(rng.sample(range(len(population)), len(population)),
                     key=fitness.__getitem__, reverse=True)[:6]
    children = []
    for _ in population:
        x, y = (population[i] for i in rng.sample(parents, 2))
        children.append(tuple(rng.randrange(3) if rng.random() < 0.10 else rng.choice(pair)
                              for pair in zip(x, y)))
    return children


def _exploit(population):
    # Contexts are independent. A best response may select a different action in each.
    return mean(max(row[(i - 1) % 3] - row[(i + 1) % 3] for i in range(3))
                for row in _mixture(population))


def coevolution(seed):
    setup = stream(seed, "genomes")
    first = [tuple(setup.randrange(3) for _ in range(4)) for _ in range(36)]
    metrics, details = {}, {}
    for arm in ("fixed", "coupled"):
        rng_a, rng_b = stream(seed, "A"), stream(seed, "B")
        a, b = first[:18], first[18:]
        trace = []
        for generation in range(32):
            # Both sides play against the pre-selection populations.
            next_a = _respond(a, b, rng_a)
            next_b = _respond(b, a, rng_b) if arm == "coupled" else b
            before, after = _mixture(a), _mixture(next_a)
            turnover = fsum(abs(x - y) for row, old in zip(after, before)
                           for x, y in zip(row, old)) / 8
            trace.append({"generation": generation + 1,
                          "response_gain": _value(next_a, b) - _value(a, b),
                          "concurrent_score": _value(next_a, next_b),
                          "turnover": turnover, "diversity": len(set(next_a)) / 18,
                          "exploitability": _exploit(next_a),
                          "a_context_zero": after[0], "b_context_zero": _mixture(next_b)[0]})
            a, b = next_a, next_b
        for field in ("response_gain", "concurrent_score", "turnover", "diversity", "exploitability"):
            metrics[arm + "_" + field] = mean(row[field] for row in trace[-16:])
        metrics[arm + "_versus_initial"] = _value(a, first[18:])
        details[arm] = trace
    metrics["effect"] = metrics["coupled_turnover"] - metrics["fixed_turnover"]
    return {
        "metrics": metrics,
        "description": "Mean strategy turnover with an evolving opponent minus with a frozen opponent, final 16 generations.",
        "caveat": "The game has a cyclic payoff. Turnover includes drift and cycling, and higher exploitability is worse.",
        "details": details,
    }


def _parity(bits):
    return sum(bits) % 2


def _team_guess(roles, bits, fallback):
    board = {role: bits[role] for role in roles}
    return _parity(board.values()) if len(board) == 3 else fallback


@lru_cache(maxsize=28)
def _parity_accuracy(roles):
    # Enumerate all eight inputs and both possible fallback guesses.
    return mean(_team_guess(roles, bits, fallback) == _parity(bits)
                for bits in product(range(2), repeat=3) for fallback in (0, 1))


def organization(seed):
    """Can identical independent bandits learn complementary choices on shared parity?"""
    n = 36
    teams = [list(range(i, i + 3)) for i in range(0, n, 3)]
    metrics, details = {}, {}
    for arm in ("stable", "regrouped", "isolated"):
        rng = stream(seed, "roles")
        env = stream(seed, "parity")
        group_rng = stream(seed, "partners")
        values = [[0.5] * 3 for _ in range(n)]
        snapshots = []
        for t in range(360):
            assignment = list(range(n))
            if arm == "regrouped":
                group_rng.shuffle(assignment)
            for base in teams:
                ids = [assignment[i] for i in base]
                roles = [_greedy(values[i], rng, 0.10) for i in ids]
                bits = [env.randrange(2) for _ in range(3)]
                fallback = env.randrange(2)
                prediction = _team_guess(roles, bits, fallback)
                for i, role in zip(ids, roles):
                    answer = bits[role] if arm == "isolated" else prediction
                    reward = int(answer == _parity(bits))
                    values[i][role] += 0.14 * (reward - values[i][role])
            if (t + 1) % 60 == 0:
                snapshots.append(_policy(values))
        roles = snapshots[-1]
        complete = mean(len({roles[i] for i in team}) == 3 for team in teams)
        metrics[arm + "_coverage"] = complete
        # Exact accuracy under uniform independent bits. Any missing bit leaves
        # equiprobable parity. Isolated individual predictions see only one bit.
        if arm == "isolated":
            metrics[arm + "_accuracy"] = mean(bits[role] == _parity(bits)
                                               for bits in product(range(2), repeat=3)
                                               for role in roles)
        else:
            metrics[arm + "_accuracy"] = mean(_parity_accuracy(tuple(roles[i] for i in team))
                                               for team in teams)
        metrics[arm + "_persistence"] = mean(
            roles[i] == old[i] for old in snapshots[-3:-1] for i in range(n))
        if arm == "stable":
            # Reassign learned policies without any parameter updates.
            shuffled = []
            for _ in range(128):
                perm = group_rng.sample(roles, n)
                shuffled.extend(_parity_accuracy(tuple(perm[i] for i in team)) for team in teams)
            metrics["partner_shuffle"] = mean(shuffled)
        details[arm] = {"roles_at_60_tick_intervals": snapshots}
    metrics["effect"] = metrics["stable_accuracy"] - metrics["partner_shuffle"]
    return {
        "metrics": metrics,
        "description": "Frozen parity accuracy with training partners minus accuracy after shuffling the same learners.",
        "caveat": "The shared board, groups and parity decoder are provided. Only role choices are learned.",
        "details": details,
    }


def _path(graph, macros, start, goal):
    """Shortest route by charged actions. A certified macro costs one action."""
    todo, visited = deque([(start, [start])]), {start}
    while todo:
        x, path = todo.popleft()
        if x == goal:
            return path
        for y in list(graph[x]) + [j for i, j in macros if i == x]:
            if y not in visited:
                visited.add(y)
                todo.append((y, path + [y]))
    raise ValueError("Unreachable node")


def _install(graph, macros, witness):
    """Check a proposed edge against the primitive graph. Never execute user code."""
    if (len(macros) >= 8 or not 3 <= len(witness) <= len(graph)
            or any(type(x) is not int or not 0 <= x < len(graph) for x in witness)
            or len(set(witness)) != len(witness)
            or any(y not in graph[x] for x, y in zip(witness, witness[1:]))):
        raise ValueError("Invalid or over-budget edge")
    edge = witness[0], witness[-1]
    if edge in macros or edge[1] in graph[edge[0]]:
        raise ValueError("Duplicate edge")
    macros[edge] = tuple(witness)


def construction(seed):
    setup = stream(seed, "graph")
    n = 24
    graph = [[(i + 1) % n, (i - 1) % n, setup.randrange(n)] for i in range(n)]
    pairs = [(x, y) for x in range(n) for y in range(n) if x != y]
    hot = setup.sample(pairs, 6)
    shift = setup.sample([pair for pair in pairs if pair not in hot], 6)
    train = [setup.choice(hot if setup.random() < 0.65 else pairs) for _ in range(96)]
    seen, macros, events = Counter(), {}, []
    train_cost, baseline = 0, 0
    for t, pair in enumerate(train):
        primitive = _path(graph, {}, *pair)
        path = _path(graph, macros, *pair)
        baseline += len(primitive) - 1
        train_cost += len(path) - 1
        seen[pair] += 1
        if (pair not in macros and len(macros) < 8 and len(path) > 2
                and (seen[pair] - 1) * (len(path) - 2) >= 3):
            _install(graph, macros, primitive)
            train_cost += 3
            events.append({"type": "build", "after_request": t + 1, "witness": primitive})
    metrics = {"structures": len(macros), "training_cost": train_cost,
               "training_no_build": baseline}
    for name, demand in (("stable", hot), ("shifted", shift)):
        draws = stream(seed, "queries")
        queries = [draws.choice(demand if draws.random() < 0.65 else pairs) for _ in range(128)]
        live, erased, use = 0, 0, 0
        for x, y in queries:
            path = _path(graph, macros, x, y)
            live += len(path) - 1
            erased += len(_path(graph, {}, x, y)) - 1
            use += int(any(edge in macros for edge in zip(path, path[1:])))
        metrics[name + "_reuse"] = use / len(queries)
        metrics[name + "_live"] = live / len(queries)
        metrics[name + "_erased"] = erased / len(queries)
        metrics[name + "_net_savings"] = baseline + erased - train_cost - live
    metrics["effect"] = metrics["stable_erased"] - metrics["stable_live"]
    return {
        "metrics": metrics,
        "description": "Actions saved per future query when validated shortcuts persist versus erasure.",
        "caveat": "A programmed frequency heuristic proposes shortcuts. Only charged actions enter the cost model, excluding planning time.",
        "details": {"graph": graph, "events": events, "hot": hot, "shift": shift},
    }
