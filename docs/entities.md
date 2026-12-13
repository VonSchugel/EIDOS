# Entities, learning and selection

The engine gives a controller one integer observation, an optional signal and a seeded source of random choices. The current worlds expose 2–64 possible observations and three actions. Controllers receive no labels for laws, neighboring identities or target meanings. A model's mutable state lives in a JSON-compatible dictionary. The implementation is in [entities.py](../eidos/entities.py) and [evolution.py](../eidos/evolution.py).

## Inspect one update

```python
from random import Random
from eidos import entities

brain = entities.make("latent", seed=42, n=8, depth=6, policy="information")
obs = 3
action, prediction = entities.decide(brain, obs, None, Random(27))
target = (obs + action + 1) % 8  # The test harness supplies the outcome.
print(action, prediction, brain["steps"], brain["trajectory"])
entities.learn(brain, obs, action, target)
```

For a prescribed sequence call `predict(brain, obs, action)` instead of `decide`. Both advance transient state. Call `learn` once, immediately after the matching forecast, to update the model. Omit that call to freeze parameters and exploration statistics. To freeze memory as well, probe a fresh deep copy per query. In the four bundled models a shallow dictionary copy suffices for prediction alone because their forecasts replace transient fields. Always deep-copy before training an independent branch.

| Architecture | Forecast mechanism | State that changes with experience |
|---|---|---|
| `random` | Upper bits of a seeded 32-bit linear congruential sequence scaled to the alphabet | Generator state. Separate action stream. |
| `fsm` | For observation x, action a, state s and alphabet size n, predict (x+s+a) mod n. Update s to (s+x+a+1) mod 4. | Four-state controller. No learned transition function. |
| `table` | Most frequent successor of each observation-action pair. Ties choose the lowest label. Unseen pairs use an available [alignment hint](alignment.md) or predict persistence. | Sparse counts over at most 3n² triples. Old evidence can impede adaptation after a law change. |
| `latent` | Score fixed code vectors by dot product with an action-dependent continuous forecast. | Learned input gains and readout matrices, recurrent trajectory, decaying action-conditioned memory. |

## Recurrent dynamics

For n ≤ 8, use d = 8. Otherwise d = 16. The first d targets are signed Walsh rows. Two nonlinear sign masks provide additional distinct vectors through n = 64. This fixed codebook makes constant target encodings impossible. Only the first d codes are guaranteed mutually orthogonal. A constant predictor can still arise, especially under noise or weak coverage. Inspect held-out errors and feature variance across observations before interpreting any projection.

Let P denote a circular one-coordinate shift, z the code of the current label and g the learned vector of input gains. Starting at zero, refine a state and predict the target code as

\[
h_{k+1} = \tanh(g \odot z + 0.1m + 0.74 P h_k), \qquad
\hat{z}' = W_a h_K, \qquad
m' = 0.6m + 0.4 P^a h_K.
\]

The update uses the chosen action and the last refined state. Gains start at one and remain in [0.65, 1.35]. Each action matrix starts with seeded values in [−0.05, 0.05] and stays within [−2, 2]. There are 200 trainable scalars at d = 8 and 784 at d = 16. The online update differentiates half the mean squared code error through the executed iterations, holding prior environmental memory and the realized halting time fixed. The default step size is 0.5. Tests compare six derivative components against central differences. This is a small predictive model with anchored targets. [I-JEPA](https://arxiv.org/abs/2301.08243) uses a different learning setup.

Fixed depth executes K steps. Adaptive depth stops at the first root-mean-square change ≤ 0.11 after the optional minimum, or at the cap of 1–16. This heuristic measures numerical convergence. [Graves's adaptive computation](https://arxiv.org/abs/1603.08983) learns halting. The clock records realized iterations separately from environmental time. Each inner step costs O(d), the single projection and decode O(d² + nd). Update work adds O(d² + Kd). Equal iteration counts only approximate cost. The world spends one energy unit per action independently of controller architecture.

**Calibration finding.** A preliminary cyclic problem with recurrence coefficient 0.30 and tolerance 0.015 gave 1,985 three-step forecasts in 2,000 trials. This left little depth variation. A sweep on that task favored 0.74 and 0.11 for varying the allocation around three. Repeating with these settings gave 114 two-step, 1,734 three-step and 152 four-step forecasts. Both runs scored all of their final 256 cases correctly. This is an in-sample implementation check. It provides no evidence for a performance advantage. To reproduce, use a latent brain with seed 42, n = 16 and cap 8. In each trial draw x and a in order with `Random(9)` shared across trials, using `randrange(16)` then `randrange(3)`. Forecast and train on (x+a+1) mod 16. The constants are `_BETA` and `_TOLERANCE`. Run changed settings only in an isolated process. EXP-002 separately uses permutations, a common budget and shuffled allocations.

## Exploration controls

* `passive` always applies action 0. It still causes an environmental transition.
* `random` draws uniformly except for the finite-state controller, which uses its native policy (x+s) mod 3. To impose identical actions on every architecture, use `predict`.
* `novelty` maximizes 1/(1+visits) for the current observation-action pair.
* `progress` adds the positive part of slow minus fast running forecast error to that novelty bonus. The averages start at one with rates 0.06 and 0.35. Random streaks can produce misleading peaks.
* `information` maximizes expected information in nats about the categorical successor probabilities under an independent Dirichlet prior of one per label and per pair. For posterior counts αᵢ, A = Σαᵢ, pᵢ = αᵢ/A and harmonic numbers H, the score is Σpᵢ(H(αᵢ) − log pᵢ) − H(A). This follows by subtracting expected categorical entropy under the posterior from predictive entropy. The implementation uses an asymptotic harmonic expansion above 64. The bonus declines with evidence even for noisy transitions. The model assumes stationarity and can still waste effort on unpredictable options. EXP-009 includes a separate comparison with a small explicit noise hypothesis.

* `survey` inventories actions in order, using action 0 to move between probes. It needs a spanning first cycle to guarantee reachability and enabled learning to store visits. See [alignment](alignment.md) for its assumptions.

The last four modes maintain auxiliary counts even for simple predictors. Novelty, progress and information break ties using the corresponding final hidden coordinates for latent agents and a seeded random draw otherwise. Every bundled policy except passive and survey explicitly applies a received symbol modulo three. This programmed coupling is a positive control. See EXP-004 for the independent learned-channel experiment.

## Reproduction and lineage

The engine calls a selector on one world's residents. It retains ceil(N/2) individuals, preserving their own lifetime statistics. It replaces the rest in their existing resource and observation slots. All selection ties begin with a seeded shuffle.

| Mode | Survivor rule |
|---|---|
| `off` | Keep the cohort. Lifetime learning can continue. |
| `objective` | Rank by 0.9 × (correct + 1)/(age + 2) + 0.1 × energy/(energy + 16). Age counts executed actions. The prior reduces extreme estimates at young ages. |
| `novelty` | Rank by mean total variation distance to the closest three other lifetime action histograms, or all others in smaller cohorts. Empty profiles use the uniform distribution. No prediction objective enters this ranking. |
| `quality_diversity` | Group by architecture, dominant action and whether a latent depth cap reaches four. Rank the best member of each bin by objective, followed by runners-up by bin rank and objective. Limited capacity can remove whole bins. |

The last rule borrows niche competition from [MAP-Elites](https://arxiv.org/abs/1504.04909). The live cohort is the only selection pool. There is no permanent elite archive. Descriptor choice, tie behavior and available slots constrain measurable diversity. Architecture counts can decline even with niche selection.

With `assortative=true`, the first parent can recombine only with a survivor of the same architecture. A singleton self-copies before mutation. This imposes a reproductive boundary. Architecture mutation can still cross it. Detecting whether populations spontaneously form isolated species remains a separate research question.

For each birth, sample two distinct survivors if available. The first supplies the architecture and loss. Depth, adaptive flag and exploration policy recombine independently. The offspring averages both learning rates, multiplies by exp(U[−0.25, 0.25]) and clips to [0.05, 0.9]. A further mutation switches one discrete trait among architecture, depth, adaptive flag or policy. The architecture choice is bounded to the four built-ins. Latent-specific traits can be neutral in other models. The new initializer gets a fresh seed. Events retain the first parent, possible second parent, actual parameter inheritance, mutated field and genome.

By default the offspring has empty experience. With `inherit=true`, compatible offspring also copy the first parent's learned matrix and gains or its table counts. Table transfer resets error traces while retaining visits implied by counts. The educational channel uses the same copy operation, leaving the receiver's transient state intact. Equal label cardinality permits copying but supplies no semantic alignment. The evolutionary channel clones a genome with a fresh initializer and resets experience. Individual deaths and births are logged even though total slot count is constant. Population growth, unrestricted program evolution and autonomous construction of new worlds remain open.

## Trusted extensions

Register extensions in the host process before validating configurations. All persistent model state must remain JSON-compatible in the brain. Never store per-run state in a registry object. Researchers must preserve extension versions and register them before replaying experiments. Python extensions have ordinary process privileges. Only installed, reviewed code belongs here. Simulation inputs can choose registered names and finite settings.

```python
from eidos import entities, evolution

class Increment(entities.Architecture):
    def forecast(self, brain, obs, action):
        return (obs + action + 1) % brain["n"]

entities.ARCHITECTURES["increment"] = Increment()
entities.OBJECTIVES["absolute"] = lambda y, p: int(y > p) - int(y < p)
evolution.SELECTORS["lottery"] = lambda population, order, keep: order[:keep]
```

Architecture hooks are `init`, `prepare`, `choose`, `forecast`, `learn`, `teach` and `parameter_count`. Set `needs_counts` to request standard evidence bookkeeping. Learning objectives supply the negative derivative for one target coordinate. The host can set a latent brain's `objective` field before a trial, with `squared` and `huber` available by default. The standard world configuration uses squared loss. A selector receives a seeded permutation of indices and must return the requested number of distinct survivor indices.

Run `python -m unittest discover -s tests -p test_entities.py` from the project root for unit, finite-difference, replay, mutation and transfer checks.
