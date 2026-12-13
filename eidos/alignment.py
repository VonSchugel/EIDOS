"""Finite graph alignment from two observed operations and optional anchor pairs.

The scorer never sees operation 2 or a target permutation. Its supervised
calibration pairs come from separate synthetic graphs with known relabelings.
"""
from functools import lru_cache
from math import exp, fsum, log

from .worlds import stream

FEATURES = ("exact_jump", "jump_conflict", "degree_agreement", "anchor_distance")
OFFSETS = (-2, -1, 0, 1, 2)


def cycle(graph):
    """Return the observed action-0 order, or None for incomplete/noncycles."""
    n = len(graph)
    if not 4 <= n <= 64:
        return None
    order, seen, x = [], set(), 0
    for _ in range(n):
        if type(x) is not int or x in seen or not 0 <= x < n:
            return None
        seen.add(x)
        order.append(x)
        x = graph[x][0]
    return order if x == 0 else None


def signatures(graph, anchors):
    n, order = len(graph), cycle(graph)
    if order is None:
        raise ValueError("Operation 0 must be a complete directed cycle")
    pos = {node: i for i, node in enumerate(order)}
    degrees = [0]*n
    jumps = [None]*n
    for x, row in enumerate(graph):
        y = row[1]
        if y is not None:
            if type(y) is not int or y not in pos:
                raise ValueError("Invalid observed shortcut")
            degrees[y] += 1
            jumps[pos[x]] = (pos[y] - pos[x]) % n
    return [(tuple(jumps[(pos[x]+r) % n] for r in OFFSETS),
             tuple(degrees[order[(pos[x]+r) % n]] for r in OFFSETS),
             tuple((pos[a]-pos[x]) % n for a in anchors)) for x in range(n)]


def features(s, t):
    equal = different = 0
    for a, b in zip(s[0], t[0]):
        if a is not None and b is not None:
            if a == b:
                equal += 1
            else:
                different += 1
    degree = sum(a == b for a, b in zip(s[1], t[1]))
    k = len(OFFSETS)
    return (equal/k, different/k, degree/k, float(bool(s[2]) and s[2] == t[2]))


def matrix(source, target, anchors=()):
    n = len(source)
    if len(target) != n:
        raise ValueError("Equal graph sizes required")
    first, second = [a for a, b in anchors], [b for a, b in anchors]
    if (len(first) != len(set(first)) or len(second) != len(set(second))
            or any(type(x) is not int or not 0 <= x < n for x in first + second)):
        raise ValueError("Invalid anchor pairs")
    left = signatures(source, first)
    right = signatures(target, second)
    return [[features(s, t) for t in right] for s in left]


def _dot(w, v):
    return fsum(a*b for a, b in zip(w, v))


def _unique(scores):
    best = max(scores)
    return scores.index(best) if sum(abs(v-best) < 1e-10 for v in scores) == 1 else None


def assign(rows, weights, anchors=()):
    """A conservative partial injection. Never break a structural tie by ID."""
    n = len(rows)
    scores = [[_dot(weights, v) for v in row] for row in rows]
    reverse = [_unique(col) for col in zip(*scores)]
    result = [None]*n
    for i, row in enumerate(scores):
        j = _unique(row)
        if j is not None and reverse[j] == i:
            result[i] = j
    reserved = {j for i, j in anchors}
    result = [None if x in reserved else x for x in result]
    for i, j in anchors:
        result[i] = j
    return result


def symbolic(source, target, anchors=()):
    """Exhaustively score every cycle-preserving rotation by shortcut agreement."""
    a, b, n = cycle(source), cycle(target), len(source)
    if not a or not b or len(b) != n:
        raise ValueError("Cycle required")
    options = []
    for r in range(n):
        m = [None]*n
        for j, x in enumerate(a):
            m[x] = b[(j+r) % n]
        if any(m[x] != y for x, y in anchors):
            continue
        agree = sum(m[row[1]] == target[m[x]][1] for x, row in enumerate(source)
                    if row[1] is not None and target[m[x]][1] is not None)
        options.append((agree, m))
    if not options:
        return [None]*n
    winner = _unique([score for score, m in options])
    return options[winner][1] if winner is not None else [None]*n


def permute(rows, rename):
    target = [None]*len(rows)
    for i, row in enumerate(rows):
        target[rename[i]] = [rename[v] if v is not None else None for v in row]
    return target


def pair(rng, n, clustered=False):
    """Sample a backbone, shortcuts and a separate noisy partial presentation."""
    order = rng.sample(range(n), n)
    graph = [None]*n
    for j, x in enumerate(order):
        low = (j // (n//2))*(n//2)
        block = order[low:low+n//2]
        choices = block if clustered and rng.random() < .75 else order
        graph[x] = [order[(j+1) % n], rng.choice(choices)]
    truth = rng.sample(range(n), n)
    target = permute(graph, truth)
    selected = rng.sample(range(n), n)
    for i in selected[:n//4]:
        target[i][1] = None
    for i in selected[n//4:n//4+n//8]:
        target[i][1] = (target[i][1] + rng.randrange(1, n)) % n
    return graph, target, truth


@lru_cache(maxsize=2)
def calibrate(shuffled=False):
    """Fit a softmax retrieval score on 30 generated support pairs, once per process."""
    weights = [0.0]*len(FEATURES)
    losses = []
    for episode in range(30):
        n = (8, 10, 12)[episode % 3]
        rng = stream(881, "calibration", episode)
        src, dst, truth = pair(rng, n)
        anchors = [(x, truth[x]) for x in rng.sample(range(n), (0, 1, 3)[episode//3 % 3])]
        labels = truth[:]
        if shuffled:
            stream(881, "null", episode).shuffle(labels)
        rows, losses_here = matrix(src, dst, anchors), []
        for x in rng.sample(range(n), n):
            scores = [_dot(weights, v) for v in rows[x]]
            peak = max(scores)
            values = [exp(s-peak) for s in scores]
            total = fsum(values)
            correct = labels[x]
            losses_here.append(log(total) + peak - scores[correct])
            for k in range(len(weights)):
                expected = fsum(prob*v[k] for prob, v in zip(values, rows[x]))/total
                weights[k] += 0.35*(rows[x][correct][k] - expected - .003*weights[k])
        losses.append(fsum(losses_here)/n)
    return tuple(weights), tuple(losses)


def align(source, target, anchors=()):
    return assign(matrix(source, target, anchors), calibrate()[0], anchors)


def predictions(mapping, operation):
    """Transfer only when both endpoints have an accepted correspondence."""
    return {mapping[i]: mapping[j] for i, j in enumerate(operation)
            if j is not None and mapping[i] is not None and mapping[j] is not None}


def observed(brain, x, action):
    """Use unique modes of table votes, possibly inherited. Exclude alignment hints."""
    votes = brain["evidence"].get(str(3*x + action), {}).get("votes", {})
    if not votes:
        return None
    best = max(votes.values())
    modes = [int(y) for y, count in votes.items() if count == best]
    return modes[0] if len(modes) == 1 else None


def transfer(sender, receiver):
    """Install revocable hints for unobserved operation-2 queries in one table."""
    n = sender["n"]
    # A new pulse supersedes the old hints even when the new map abstains.
    removed = len(receiver.pop("alignment", {}))
    def support(brain):
        return [[observed(brain, x, a) for a in (0, 1)] for x in range(n)]
    first, second = support(sender), support(receiver)
    if not cycle(first) or not cycle(second):
        return dict(applied=False, value=0, removed=removed,
                    reason="incomplete or non-cyclic backbone")
    mapping = align(first, second)
    outputs = predictions(mapping, [observed(sender, x, 2) for x in range(n)])
    hints = [[x, y] for x, y in sorted(outputs.items()) if str(3*x + 2) not in receiver["evidence"]]
    if hints:
        receiver["alignment"] = {str(3*x + 2): y for x, y in hints}
    return dict(mapping=mapping, hints=hints, applied=bool(hints), value=len(hints), removed=removed,
                reason="received" if hints else "no transferable unseen pairs")
