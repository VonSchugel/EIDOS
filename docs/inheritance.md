# EXP-013 · Selection, age and inherited experience

**Question.** Does copying acquired predictive state through several generations improve forecasts on unseen transitions immediately after the underlying rule changes? A second question concerns the cost in architecture diversity. The protocol uses EIDOS controllers, online learning, selectors and offspring generation. It controls observations and actions in a separate experiment loop. A study is replayable from its seed and code version.

```powershell
python -m eidos study EXP-013 --seed 37
python -m unittest discover -s tests -p test_inheritance.py -v
```

[Source](../eidos/study_inheritance.py) · [Tests](../tests/test_inheritance.py) · [Controller and mutation definitions](entities.md)

## Why separate the mechanisms?

EXP-003 allows successful residents to survive, accumulating more experience than newborns. Its final test includes training cases. Improvement there could come from earlier exposure or a longer lifetime. [Real et al.](https://arxiv.org/abs/1802.01548) made age part of selection in architecture search. Here full turnover removes variation in resident age among replacement treatments. [Bifet et al.](https://proceedings.mlr.press/v11/bifet10a/bifet10a.pdf) distinguish testing each example before training from evaluation on a reserved set. We use the former for selection and the latter for the primary endpoint.

Published results suggest opposing possibilities. [Lyu and colleagues](https://www.se.rit.edu/~travis/papers/2021_EvoStar_Weight_initialization.pdf) report that inheriting weights improved their neural architecture searches. [Sasaki and Tokoro](https://pubmed.ncbi.nlm.nih.gov/10648951/) report an adaptability advantage for lower inheritance in changing environments. These are author-reported results on different tasks. Our transfer operation copies either continuous parameters or discrete transition counts. A result for their mixture cannot isolate which type caused a gain.

## Controlled design

Each seed draws one common set of founders, a hidden family of operations, a global split and four presentation orders. The eight founders are one random predictor, one finite-state controller, three table predictors and three latent controllers. A latent controller starts with adaptive depth capped at three.

1. **Reserve six pairs.** For each of three actions, withhold two of eight observation labels uniformly. The other six labels per action form the 18 training pairs. All generations, arms, ancestors and offspring use this same split. An observation or target label can still appear in another transition.
2. **Conceal the law.** Draw a random labeling of the eight elements of a cyclic group. Assign the three actions distinct offsets drawn without replacement from 0–7. An action adds its offset modulo eight in the hidden coordinates. Zero is possible, so a persistence predictor can succeed by prior design. A uniformly sampled nonzero offset added to all three actions creates the shifted regime. Every successor changes. The labeling and offsets are available to the researcher only.
3. **Match opportunities.** At each of four stages, each resident predicts the next label on the same shuffled sequence of 18 forced queries, one per training pair. After each forecast the correct successor is supplied to the learning hook. Each arm accounts for 576 training actions. The recorded step count includes realized internal computation during training. Evaluation work is excluded. Forced actions remove exploration differences. They also mask the behavioral consequences of policy mutations.
4. **Match ages.** In replacement arms, select four of eight parents after stages 0, 1 and 2. Each contributes twice as primary parent and twice as partner. The eight offspring fully replace the cohort. Each agent reaches age 18 at evaluation. There are 24 births per replacement arm. The learning-only benchmark keeps all founders and reaches age 72. Comparisons with this older cohort combine replacement, ancestry and experience.
5. **Fork before adaptation.** Immediately after the final birth, duplicate the cohort. The stationary branch keeps all offsets. The shifted branch changes every offset before its last 18 training queries. The same prompts occur in both branches. Their ancestry and final architecture diversity agree exactly. This design measures adaptation to one shock within a lifetime. It cannot show post-shock evolution.

The 14 main arms comprise two regimes crossed with learning only and six replacement conditions. Each selector runs with learned-state transfer disabled and enabled.

| Selector | Parent choice |
|---|---|
| Random | First four in a seeded shuffle, independent of accuracy. Inheritance on and off produce exactly the same genomes and lineage in this arm. |
| Objective | Highest standard EIDOS quality. Every resident has the same energy of 16 and age of 18, so rank depends on the number of correct forecasts before each update. |
| Niche | Standard quality-diversity ranking. All action histograms tie at six per action, so effective niches come from architecture and latent depth bucket. |

Selection scores count a single pass per generation. A table learner without inherited counts must use its persistence fallback on every first visit. Objective selection can therefore favor persistence, accidental guesses or useful inherited memory. The design does not estimate eventual learning capacity.

The standard offspring routine recombines depth, adaptive flag, policy and learning rate, and mutates a discrete trait. Seed streams for tie order, parent assignment and each birth are separate from the law generator. Inheritance permits copying compatible table counts or latent gains and readout matrices from the first parent. Other offspring start fresh. Architecture changes can prevent copying. `transfers` counts actual copies. Numerical parameters, active architectures and internal work can diverge even at equal numbers of training actions.

## Estimands and diagnostics

**Primary effect.** Subtract `shifted_objective_off_held_out` from `shifted_objective_on_held_out`. Each accuracy averages all 48 forecasts from eight residents and six never-trained pairs. A positive difference favors enabling transfer throughout the run. The contrast includes changes to parent selection in subsequent generations. It is an effect of the policy of permitting transfer among compatible offspring.

**Immediate transfer control.** Reproduce the objective arm with fresh initialization at the first two births and copying enabled at the final birth only. The code checks every parent, partner, genome and mutation against the fully fresh arm. The two additional branches appear in `details.last_copy`. For each regime, `last_copy_held_out`, `last_copy_pre_seen` and `last_copy_delayed_seen` report this arm minus the matched fresh arm. This isolates the immediate copy intervention under the ancestry induced by earlier fresh initialization.

| Recorded field | Interpretation |
|---|---|
| `held_out` | Frozen accuracy on the six reserved pairs following final training. |
| `pre_seen` | Frozen accuracy just before final training on the 18 pairs encountered in prior stages. For new offspring, personal exposure depends on inheritance. The targets reflect the branch's current law. |
| `seen` | Frozen accuracy on the 18 final training pairs after the entire pass. |
| `delayed_seen` | Accuracy on the first six final training pairs after at least 12 intervening training updates. These measure retention of familiar cases. |
| `diversity` | One minus the sum of squared final architecture shares. Zero denotes a single surviving architecture. Eight agents across four equally represented architectures would score 0.75. |
| `steps`, `transfers` | Total training iterations and actual transfers across the trajectory, counting the shared prefix once per arm. |

Evaluation uses copies without learning. Latent memory starts empty at each query. Finite-state predictions use the saved controller state independently for each query. The random predictor advances a private generator for each panel. The optional stored `held_out_predictions` rows follow final resident order, and `held_out_targets` follows `held_out_queries`. Recompute the hit fraction directly from these arrays. `history` and `births` identify the cohort, online scores, action counts and lineage at each stage.

Secondary metrics include objective minus random replacement at fixed inheritance, named for example `stationary_objective_minus_random_on_delayed_seen`. The objective on-minus-off diversity contrast is `shifted_inheritance_diversity`. Negative values indicate lost architecture diversity. Compare the stationary and shifted retention contrasts before interpreting a gain on familiar cases.

## Decision limits

Treat a seed as the independent unit. Individuals share prompts, ancestry and laws. Different regimes also share three stages of training. One run can be heavily influenced by the identity operation, and one more correct prediction changes a panel score by 1/48. Report the paired effect and uncertainty across fresh seeds alongside diversity. Secondary contrasts are exploratory. An improvement on familiar cases alone provides insufficient evidence to enable transfer by default. Decide the acceptable diversity loss before any adoption trial. Further work should separate table from neural transfer, vary shift magnitude and evaluate multiple generations after a change.

The tests check reproducibility, exact panel reconstruction, equal action exposure, age, lineage and frozen probes. A learning-hook test observes every training pair and rejects any test-pair contamination. Development and timing checks used seeds outside the reserved 7100–7163 range.
