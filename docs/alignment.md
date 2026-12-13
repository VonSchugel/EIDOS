# EXP-011 · Learning a correspondence between worlds

Can a predictor translate an unobserved operation into a new alphabet after seeing two other operations on both sides? The first [transfer pilot](../results/REPORT.md) supplied the translation. Here the learner must propose correspondences or leave them empty.

[Scorer](../eidos/alignment.py) · [Study](../eidos/study_alignment.py) · [Tests](../tests/test_alignment.py) · [Results](../results/STAGE2.md)

## Why a partial matcher

[Fey et al.](https://arxiv.org/abs/2001.09621) study how neighborhood consistency can refine a correspondence. [Xu et al.](https://openreview.net/pdf?id=ryGs6iA5Km) examine limits on distinguishing graph structures by aggregation. Our design uses a small amount of manually specified local structure and explicitly allows abstention. The shortcut-free cycle is a direct identifiability check. Every rotation preserves the entire visible graph. Even unlimited message passing cannot uniquely choose a correct rotation on those observations alone.

A global alternative is approximate quadratic assignment, such as [SciPy's FAQ implementation](https://docs.scipy.org/doc/scipy/reference/optimize.qap-faq.html). It seeks a complete permutation and can reach a local optimum. That tradeoff has little appeal here because there are only n cycle-preserving rotations to enumerate. We use exhaustive rotation search as the stronger task-specific competitor. The [2026 preprint on seeded graph matching](https://arxiv.org/abs/2602.06832) analyzes recovery under a different random graph model. Its theoretical conditions do not certify our corrupted shortcuts or our fitted score. We report empirical errors on the specific generator below.

## Construct the observations

In a source with n labels, action 0 follows one directed cycle through all nodes. Action 1 gives each node one shortcut. Draw an independent random relabeling to construct the target. Mask one quarter of target shortcuts and redirect another eighth, rounding both counts down. The cycle remains complete. On the test graph this means 24 labels, six missing shortcuts and three incorrect shortcuts. In calibration, each shortcut has a uniform destination. In evaluation, choose the destination uniformly within the node's contiguous half of the cycle with probability 0.75, and uniformly in the whole cycle otherwise. The two sets share the cycle family despite the change in size and shortcut law.

Action 2 is an independent permutation in the source. Its conjugate under the relabeling is the entire hidden target test. The matcher receives only operations 0 and 1 plus any declared anchor pairs. The evaluator separately holds the true correspondence and the correct target outcomes. The third operation becomes available on the source side only for applying the proposed correspondence.

## What is supplied and what is fitted

1. For each candidate pair compare five cycle-relative positions, from two steps behind to two ahead. Count agreements and conflicts of visible shortcut jump distances modulo n, each divided by five. Missing comparisons contribute zero. Count equal observed shortcut in-degrees divided by five. The last feature indicates equal vectors of forward distances to one or more supplied anchors.
2. Fit four linear weights via online softmax retrieval with step size 0.35 and shrinkage 0.003. Use 30 synthetic graph pairs, 300 labeled source nodes, sizes 8, 10 and 12, zero, one or three anchors, and fixed calibration seed 881. Supervision consists of generated true node correspondences. Calibration is cached per process. Neither test errors nor new test examples change the weights. All reported seeds share the fitted calibration, so their spread omits calibration uncertainty.
3. Accept a match only if each endpoint uniquely prefers the other. Scores differing by less than 1e-10 from the best tie. An anchor has priority over conflicting predictions. An unassigned node stays unassigned. The resulting partial injection need not preserve every visible edge.
4. Translate a source pair only when both endpoints have assignments. For all remaining queries predict the current symbol, the same fallback as a table without evidence. Score all 24 target queries including abstentions. Node accuracy, assignment coverage and query coverage measure different steps of this process.

The fixed score uses weights (1, −1, 1, 1). A shuffled learner sees scrambled calibration labels. Raw transfer uses identity indices. Symbolic search maximizes agreement of observed shortcuts across all anchor-compatible rotations and abstains on a tied maximum. The oracle uses the true map. The primary case has zero anchors. On an intact cycle a single anchor fixes the rotation, so the one- and three-anchor conditions are diagnostic.

Three negative controls replace the target operation with an independent permutation, replace only the observed target shortcuts with unrelated ones, or remove all shortcuts and anchors. The final case scores abstention. See the [decision criteria](stage2-plan.md) for how failures affect the recommendation.

## Live use

The [example pair](../examples/alignment.json) is a deliberately constructed eight-state illustration. The [isolated copy](../examples/no-alignment.json) differs only in its channel list. Use separate runs and compare at tick 108.

```powershell
python -m eidos --db pair.sqlite3 simulate --config examples/no-alignment.json --steps 108
python -m eidos --db pair.sqlite3 simulate --config examples/alignment.json --steps 108
python -m eidos --db pair.sqlite3 serve --open
```

The survey policy attempts all pairs for each action in order. It uses action 0 to return to unvisited inputs and goes random after complete coverage. It is an imposed data collection policy outside the mutation choices. It can stall without a spanning action 0 or with learning disabled. Imported hints never count as completed visits.

At each declared pulse the channel uses the first table controller in each world, with equal alphabet sizes of 4–64. A table contributes the unique modal successor for a pair or a missing value. Prior teaching or experience inheritance may affect those votes. Hints themselves never become votes. The controller needs a complete observed first cycle at both ends. The same calibrated matcher then runs without anchors. It emits predictions exclusively for third-operation queries with no receiver evidence. Local observations take precedence.

A new pulse replaces old hints even if the new attempt fails. Multiple incoming pulses take effect in declaration order. Migration clears the traveler's hints. Inspect the direction, actor, recipient, mapping, hints, removed count or abstention reason on the event, where available. A recorded delivery alone says nothing about usefulness. Compare predictions before the first local observation with their actual outcomes. In changing environments hints can become stale between pulses.
