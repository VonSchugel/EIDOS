# EXP-012 · Compositional depth

**Question.** Can a learned stopping policy assign recurrent updates more effectively than a constant depth when transformations compose, state labels change, and some primitive transitions are hidden?

Run the protocol from the project root. These are development seeds.

```powershell
python -m eidos study EXP-012 --seed 17
python -m eidos pilot EXP-012 --seed 20 --repeats 8 --workers 2
python -m unittest discover -s tests -p test_composition.py -v
```

The primary endpoint is adaptive accuracy minus fixed-five accuracy on exactly the same 144 queries, with model, observations, total recurrent updates and total transition slots held fixed. Report the difference in percentage points. A seed is the statistical unit. Queries within each size share a budget and are dependent. The larger, longer subset and other controls diagnose *why* the endpoint changed.

## What the task gives the model

An episode starts with a single labeled state and three primitive transformations. A glyph selects one transformation through an unknown correspondence shared across worlds in that seed. The learner receives the observed parts of the primitive tables and consumes one frame per internal step. Each frame has a glyph and five noisy sensor bits. The task is to return the state at a hidden endpoint.

All test streams have eight frames. Only one sensor frame has the end-of-word signature. Other frames use its negation. Each bit independently flips with probability 0.16. Subsequent glyphs continue to transform the pointer after the endpoint. There is no padding marker, explicit length field or absorbing answer state. The signature and glyph mapping are redrawn per seed. A sensor provides real side information about timing, which limits any claim about learning to estimate difficulty autonomously.

**Training.** Generate 96 worlds with eight states and three random permutations. Word lengths 2, 3 and 4 occur equally often. Primitive tables are complete. Training receives the endpoint and its time, with no intermediate path labels or correct relation indices. Three passes give 288 endpoint updates and 864 sensor updates.

**Evaluation.** Freeze one model and cross sizes 8, 16 and 32 with lengths 2, 4, 6 and 8. For each cell, draw six worlds with independently generated single-cycle transformations and six with affine permutations. Affine maps have odd multipliers greater than one and odd offsets modulo the state count. All transformations in a world receive the same random conjugation of state labels. Generator families are held out by construction. The training distribution over permutations can still include individual cycles. Numeric glyphs keep their learned meanings across worlds.

Before choosing a start or word, mask one eighth of the source rows of each primitive independently. Hidden destinations remain in the scoring environment. Controllers receive visible edges and missing-value markers. Coverage is the fraction of true paths whose every edge was visible. Masked trials all count. A hidden edge need not make a query insoluble, since another path may lead to the same answer and some missing values are inferable from permutation constraints.

## What is learned

The latent state is a probability distribution over labels. Initially all mass is at the start. A shared 3 × 3 matrix of trainable logits maps each glyph to a softmax over the three possible relations. Each refinement sends mass down all three relations weighted by those probabilities. At a masked edge that share stays at its source. The resulting distribution is the input to the next refinement. Its maximum-mass label is a candidate prediction. Relabeling states permutes the probability coordinates, with index-based tie breaking at readout.

The training objective is log probability of the observed endpoint. For each step, sum previous state mass times the future likelihood of each relation's successor. Multiply that sum by the relation probability and divide by endpoint likelihood to obtain its posterior. Subtract the prior relation probability, accumulate across repeated glyphs and update the logits by gradient ascent at rate 0.25. This exact forward-backward calculation integrates over latent action sequences. Training never supplies a correct path.

A separate six-parameter logistic head learns to predict whether the current step is final. It uses five sensor weights and a bias, with online cross-entropy updates at rate 0.08. The complete model has 15 trainable scalars. Stable summation and separate seed streams keep training and evaluation deterministic on a fixed runtime. The update rule, pointer memory, frame order, missing-edge fallback, admission threshold and budget allocator are supplied by the experimenter.

## Controls and work accounting

Within each size, shuffle 48 queries. Spend 240 updates per neural arm, bounded between 2 and 8 per query. Given B remaining updates and r later queries, allow at least max(2, B − 8r) and at most min(8, B − 2r) now. This can override a local halt decision, especially near the end of a panel. Each arm therefore performs 720 updates and evaluates 40,320 primitive transition slots. Runtime can differ due to branching and memory allocation.

The adaptive, fixed, shuffled and cue-shuffle arms share a readout. Beginning with step two, keep the prefix distribution having the highest nonnegative halt logit among visited frames. If none qualify, read the last distribution. Every scheduled refinement still executes. This lets fixed-depth inference retain an earlier candidate without knowing the true terminal time.

| Arm | Mechanism | Diagnostic |
| --- | --- | --- |
| Adaptive | Halt at the first permitted nonnegative logit, or at the allowed maximum | Main treatment |
| Fixed | Always execute five steps | Matched primary comparator |
| Shuffled | Randomly reassign realized adaptive depths within each size | Tests whether matching depth to the query helps |
| Cue shuffle | Permute sensors within each word and rerun adaptive allocation | Tests reliance on alignment of the end signal |
| Oracle | Supply true length and read the final learned pointer | Timing reference with privileged information |
| Untrained | Use initial random relation logits at oracle depth | Measures the value of training given the same timing privilege |
| Rewired | Shuffle visible destinations within each relation at oracle depth, preserving masks | Tests dependence on the observed structure |
| Symbolic | Supply true length and glyph mapping, follow visible edges, stay at gaps | Hard traversal reference with a different operation cost |

The oracle sees the true time and bypasses sensor-based readout. It can still fail on partially observed trajectories. Agreement with symbolic traversal can result from accurately learning the three glyph associations. Neither control solves missing-edge inference in general. No test-time feedback enters the neural parameters. The seed-specific training report exposes the true glyph mapping only for human inspection.

## Interpreting and checking results

The archive saves each predicted label, target, realized depth, generator and visibility flag in `details.trials`. Inspect `details.work` for actual effort by size, `details.cells` for the factorial comparison, and `details.training` for online losses and fitted attention. Training losses summarize predictions made *during* each epoch. They are not validation losses. `exact_halt` counts exact allocated lengths, even when the readout retains a different prefix.

First check oracle versus fixed. A negligible gap leaves little evidence that better allocation would help. Next compare adaptive with shuffled depths and disrupted cues. Compare oracle with untrained and rewired predictions to distinguish learned routing from a lucky stop. Finally inspect both generators and the 48 trials per seed with size above eight and length above four. Strong performance remains evidence about supervised routing within this scaffold. Autonomous program discovery, architecture evolution and general latent reasoning require different tests.

The development run on a Latitude 5410 with Python 3.9.13 took a median 0.128 seconds per complete protocol call over seeds 0, 1, 9, 12 and 17 in one process, excluding imports and archive writes. This timing is descriptive. At seed 17, the oracle and symbolic method each answered 82 of 144 correctly, compared with 77 fully visible paths. Correct guesses on incomplete paths therefore cannot by themselves establish reconstruction. A next comparison should add a symbolic baseline that completes uniquely determined missing edges, then examine tasks where multiple completions are consistent.

The tests enumerate all 81 action words of one four-step instance independently, compare its likelihood and all nine numerical derivatives, verify mass conservation and relabeling, poison unread frames and recompute scores and work from trial records. These checks establish consistency of this implementation only.

## Research context

[Pointer Networks](https://arxiv.org/abs/1506.03134) motivate indexing variable-sized inputs through learned attention. Here the model scores three relation types and propagates a distribution over states. [Bevilacqua et al.](https://proceedings.mlr.press/v202/bevilacqua23a.html) investigate invariance across graph transformations and larger inputs. This experiment builds permutation equivariance into traversal, so size transfer partly reflects an architectural prior. [Adaptive recurrent graph computation](https://proceedings.mlr.press/v306/sun26e.html) motivates varying test-time depth without changing parameter counts. Our independent comparison explicitly balances recurrent effort and exposes a noisy, supervised timing cue. These choices define a small CPU experiment and do not replicate those papers.
