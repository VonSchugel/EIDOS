"""EXP-011. Can correspondence scores support transfer to a larger graph?"""
from .alignment import (assign, calibrate, FEATURES, matrix, pair, permute,
                        predictions, symbolic)
from .worlds import stream


def _score(guesses, actual):
    # Same persistence fallback as the untrained lookup controller.
    return sum(guesses.get(x, x) == y for x, y in enumerate(actual))/len(actual)


def _rename_op(op, truth):
    return [row[0] for row in permute([[v] for v in op], truth)]


def _evaluate(source, target, truth, anchors, operation, actual, broken):
    # The fitting boundary is before access to operation 2 and truth.
    rows = matrix(source, target, anchors)
    learned = assign(rows, calibrate()[0], anchors)
    n = len(rows)
    mappings = dict(learned=learned, symbolic=symbolic(source, target, anchors),
                    uniform=assign(rows, (1., -1., 1., 1.), anchors),
                    scrambled=assign(rows, calibrate(True)[0], anchors),
                    raw=list(range(n)), lookup=[None]*n)
    guesses = {arm: predictions(m, operation) for arm, m in mappings.items()}
    scores = {name: _score(guess, actual) for name, guess in guesses.items()}
    scores["rewired"] = _score(guesses["learned"], broken)
    scores["rewired_lookup"] = _score({}, broken)
    scores["oracle"] = _score(predictions(truth, operation), actual)
    return dict(anchors=anchors, mapping=learned, scores=scores,
                coverage=sum(j is not None for j in learned)/n,
                match=sum(a == b for a, b in zip(learned, truth))/n,
                query_coverage=len(guesses["learned"])/n,
                predictions=[guesses["learned"].get(x, x) for x in range(n)])


def alignment(seed):
    n = 24
    source, target, truth = pair(stream(seed, "graph-011"), n, clustered=True)
    order = stream(seed, "anchors-011").sample(range(n), 3)
    operation = stream(seed, "queries-011").sample(range(n), n)
    actual = _rename_op(operation, truth)
    broken = stream(seed, "negative-011").sample(range(n), n)
    cases, metrics = [], {}
    for count in (0, 1, 3):
        anchors = [[x, truth[x]] for x in order[:count]]
        result = _evaluate(source, target, truth, anchors, operation, actual, broken)
        cases.append(result)
        for name, value in result["scores"].items():
            metrics[f"{name}_{count}"] = value
        for name in ("coverage", "match", "query_coverage"):
            metrics[f"{name}_{count}"] = result[name]
    # Without shortcut observations, every unanchored rotation is equivalent.
    ring = [[(x+1) % n, None] for x in range(n)]
    abstained = assign(matrix(ring, permute(ring, truth)), calibrate()[0])
    metrics["symmetric_abstention"] = abstained.count(None)/n
    # Remove cross-graph shortcut agreement while retaining the observed cycle.
    alternate = pair(stream(seed, "unrelated-011"), n, clustered=True)[1]
    damaged = [[target[x][0], alternate[x][1]] for x in range(n)]
    control = assign(matrix(source, damaged), calibrate()[0])
    metrics["unrelated_support"] = _score(predictions(control, operation), actual)
    metrics["effect"] = metrics["learned_0"] - metrics["lookup_0"]
    metrics["over_uniform"] = metrics["learned_0"] - metrics["uniform_0"]
    metrics["over_symbolic"] = metrics["learned_0"] - metrics["symbolic_0"]
    metrics["negative_effect"] = metrics["rewired_0"] - metrics["rewired_lookup_0"]
    metrics["support_effect"] = metrics["unrelated_support"] - metrics["lookup_0"]
    metrics["specificity"] = metrics["effect"] - metrics["negative_effect"]
    weights, losses = calibrate()
    return dict(metrics=metrics,
        description="Learned alignment minus persistence lookup on 24 unseen target transitions, without anchors.",
        caveat="Known cycle structure and supervised synthetic pairs provide strong priors. A successful transfer can come from the features alone.",
        details=dict(size=n, source=source, target=target, truth=truth, cases=cases,
                     source_operation=operation, evaluated_operation=actual, rewired_operation=broken,
                     features=FEATURES, weights=weights, calibration_losses=losses,
                     scrambled_weights=calibrate(True)[0], symmetric_mapping=abstained))
