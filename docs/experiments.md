# Pilot protocols · version 1.0

This document covers the original ten protocols. The [second evaluation](../results/STAGE2.md) adds [learned graph alignment](alignment.md), [compositional depth](composition.md) and [experience inheritance](inheritance.md). In 0.2.0, `pilot all` runs all thirteen. Use `replicate results/pilot.json` for the original ten on the earlier seeds.

Run a single seed from the repository root with any code from EXP-001 through EXP-010.

```powershell
python -m eidos study EXP-004 --seed 101
python -m eidos pilot EXP-004 --seed 2000 --repeats 16 --workers 2
python -c "from eidos.experiments import run; import json; print(json.dumps(run('EXP-004', 101), indent=2))"
python -m unittest discover -s tests -p test_experiments.py -v
```

The Python function returns a JSON-compatible record without changing an open simulation. The CLI and Studio use the same function and archive its result. The pilot resamples paired seed effects 4,000 times for an exploratory percentile interval and lists per-seed digests. EXP-003 and EXP-006 instantiate the live engine. EXP-001, 002, 005 and 009 drive shared predictors with controlled inputs. EXP-004, 007, 008 and 010 have purpose-built interaction loops. Their records contain selected traces or sufficient summaries. Re-execute a seed for the full computation. They do not create branchable checkpoints in the live Cosmos.

## Reading an effect

The independent unit is a seed. Each seed generates a matched set of worlds, prompts or populations for its comparisons. `metrics.effect` is one signed difference per seed. In accuracy experiments, 0.10 means ten percentage points. Explain the sign in the units below. A larger number can indicate increased turnover or greater sensitivity without any improvement in competence.

Declare the test seeds, primary outcome, minimum useful effect, and planned exclusions before confirmation. For a pilot, plot all seed differences and report dispersion as well as the mean. Keep null outcomes and failures. Repeating one seed verifies reproducibility and adds no independent observations. Windows, individuals, messages and actions in a seed share history. Treat secondary comparisons as exploratory. If claiming multiple discoveries, plan independent replications and adjust for the family of claims. A small interval around zero can result from an uninformative or saturated task.

Seeds 0, 12 and 17 were used during development and checks. An initial 72-example depth pilot reached ceiling at seed 0. The final version uses 36 examples, separates model and task generation, and adds forecast error as a secondary outcome. This is a design revision, so claims require independent confirmation. The other tests below are engineering checks or hypotheses, not established properties of emerging intelligence.

## EXP-001 · Structural discovery

Two arbitrary permutations act on 11 labels. A third action applies one of the four ordered length-two words over those primitives. A training sweep contains both complete primitive tables and three support examples of the composite. FSM, table and latent predictors get the same 12 shuffled sweeps. A uniform random predictor gives a separate sampled baseline. Results distinguish seen examples and eight withheld composite inputs. **Effect** is latent accuracy minus table accuracy on the eight.

The symbolic comparator enumerates the four words and chooses the lexicographically first survivor. Candidate count records ambiguity. It sees a much stronger prior than the learners. A random label conjugation preserves the laws. Both primitive tables are exposed under the new labels for three sweeps, without any new composition labels. The clean subset also removes probes whose *numeric input label* occurred among the original three support examples. Check its size. Aggregated isomorphic accuracy can otherwise include favorable collisions.

Only the symbolic comparator is tested on fresh 17-label primitives with the same and a different word. It supplies a structural positive control. Success on the small neural probe alone cannot establish size transfer. A useful follow-up would vary composition lengths and test a size-independent neural architecture on disjoint primitive families. The [CLRS benchmark](https://arxiv.org/abs/2205.15659) and [Jürß et al.](https://proceedings.mlr.press/v231/jurss24a.html) motivate larger test instances and explicit disclosure of algorithmic hints.

Two secondary diagnostics in EXP-001 measure representation spread. Each label is encoded from cleared memory before and after training. The mean coordinate variance is tr(C)/d for covariance C. The participation ratio tr(C)² / tr(C²) measures how many variance directions contribute effectively. A well-spread fixed encoder can still fail every withheld prediction.

## EXP-002 · Latent computational depth

Each of 4, 6 and 8 labels receives three random permutation actions. Each model sees 36 draws with replacement, with training depth drawn uniformly from 1 through 6. The eight-dimensional code and 200 trainable scalars are shared across evaluation arms within each size. Evaluate every state-action pair in a randomized order with weights frozen and memory cleared for each query. Some pairs were seen in training. Difficulty comes from more transitions per fixed training budget.

The fixed arm uses three refinements per query. The adaptive arm applies the residual-based halt rule subject to exact remaining quota. For budget remaining B and r later queries, the current minimum is max(1, B − 6r) and maximum is min(6, B − r). Thus both spend 162 updates across the three sizes. A third arm shuffles the realized adaptive depths among queries. One- and six-step runs show sensitivity at *different* costs. Halting overhead and total wall time can differ. The shared weights control for model size without testing separate optimization for each schedule.

**Effect** is adaptive minus fixed accuracy, averaging the three sizes equally. A negative `mse_difference` favors adaptive forecast precision. Check the fraction of non-three-step trials and shuffled performance before attributing a difference to allocation. [Graves](https://arxiv.org/abs/1603.08983) studied trainable halting and [Geiping et al.](https://proceedings.neurips.cc/paper_files/paper/2025/hash/3b01972cf31e6fa0fe29e4b8b5c2a0a1-Abstract-Conference.html) investigated recurrence in a much larger language model. This test uses a programmed halt rule on finite, nonlinguistic transitions.

## EXP-003 · Evolution of predictive competence

Each run begins in an eight-label algebraic world with a random observation permutation, one FSM, one random controller, two table learners and two latent learners. Initial energy is 24 per slot, stock is 36 and recharge is three per tick. Actions are resource limited. Five arms compare lifetime learning alone, objective selection, nearest-neighbor behavioral novelty, niche-based selection and objective selection with compatible learned-state inheritance. Selection replaces three slots at ticks 24, 48, 72 and 96. The run ends at tick 119, before a further replacement.

**Effect** is objective selection minus learning alone on the final common panel. The panel scores each resident on all 24 transitions in a fixed order without learning. Transient state starts from a copy, with latent memory cleared. The panel can include familiar cases. Window records include activity, correct count, architecture counts, panel accuracy and Simpson diversity, 1 − sum of squared architecture shares. Birth summaries identify the primary parent. The engine additionally records the second parent and mutation for live runs. Interpret with survivor age, opportunity costs and inheritance in view. A matched-age neutral replacement control would help distinguish selection from rejuvenation.

## EXP-004 · Emergent communication

One learner privately observes a uniform four-way cue and chooses one of four arbitrary messages. The other sees only the message and chooses a response. Both get the same binary success feedback. Each updates only its selected value with learning rate 0.10 and explores with probability 0.12. Tables start at 0.5, ties are randomized during training, and frozen evaluation breaks ties by index. No example codebook is supplied. Record mappings every 400 interactions through 3,200.

**Effect** is accuracy with the trained partner minus accuracy when a message comes from an independent uniform donor cue. Exhaustive evaluation of all 16 ordered pairs preserves the sender's marginal distribution and gives exactly 0.25 under disruption. Listening is the fraction of response changes under this intervention. Signal bits equal entropy of the deterministic frozen messages under a uniform cue. Stability compares both final codebooks with their previous three snapshots, including unused receiver entries. Demand an accuracy loss and stable behavior across fresh pairs. Reusing the same four cues tests a convention, with no evidence about compositional language or unfamiliar cues. See [Lowe et al.](https://ifaamas.org/Proceedings/aamas2019/pdfs/p693.pdf) and the [2025 survey of emergent language](https://link.springer.com/article/10.1007/s10458-025-09691-y).

## EXP-005 · Cross-universe transfer

A source table sees a full 13-cycle and two unrelated permutations. A target relabels all three consistently. One known correspondence and the complete target cycle allow an adapter to follow predicted source and observed target successors to infer the remaining mapping. The aligned arm transports the other two action tables through this map. The raw arm copies them by numeric label. Cold start receives only the target cycle.

Probe all 26 other transitions after 0, 6, 13 and 26 target examples, using the same random teaching order. Later probes include seen examples. **Effect** is aligned minus cold trapezoidal area under the accuracy curve, divided by 26. Broken-law probes replace both target permutations independently and measure accuracy before teaching. Perfect aligned transfer is an implementation check under strong alignment assumptions. The method does not learn to identify a bridge autonomously.

The secondary latent arms train eight shuffled passes through the source tables. They copy gains and matrices into a fresh model for the two transfer arms. Aligned transfer uses the table-derived inverse correspondence to translate both target inputs and outputs into source coordinates. Raw transfer skips this translation. A third model starts fresh. All see the target cycle, then the same 26 examples in order. The alignment is supplied externally, so this comparison measures how useful it is to the predictor. It cannot demonstrate spontaneous alignment.

## EXP-006 · Inter-universe influence

A seven-label algebraic sender feeds a relational world with three heterogeneous recipients over 96 ticks. Compare isolation, transmission every third tick and a partial map dropping odd symbols. The same source history is available in every arm. At broadcast ticks each recipient with a delivered symbol takes that value modulo three as its action. The archive includes every scheduled transmission in the receiving arms.

**Effect** is full-link minus isolated pairwise agreement, averaged over the 32 scheduled ticks. Between-tick agreement and predictive accuracy help identify spillovers. A common signal forces synchrony by construction. This positive control tests delivery and selective suppression. EXP-004 examines learned listening.

## EXP-007 · Coevolution

Two populations of 18 encode a move in each of four contexts. The payoff is an equal mixture of cyclic three-action contests, scored −1, 0 or +1. In each generation, rank against all current opponents, retain six parents, recombine by locus and redraw each locus with probability 0.10. Compare simultaneous updates against a fixed initial opponent population. Each side sees the other's pre-selection cohort.

**Effect** is evolving-opponent minus fixed-opponent turnover for the first population, averaged over generations 17 through 32. Turnover is mean total variation between successive action distributions across contexts. Response gain evaluates offspring against the previous opponent. Concurrent score uses the new opponent. Exploitability is the best payoff against the focal population of an opponent selecting optimally for each context. Unique-genome fraction describes diversity. The final comparison against initial opponents checks forgetting. [Rosin and Belew](https://pubmed.ncbi.nlm.nih.gov/10021751/) motivate checking historical opponents. The present cyclic game can produce persistent drift and counter-strategies without cumulative improvement.

## EXP-008 · Emergent organization

Thirty-six learners form twelve trios. Each selects one of three hidden independent bits to read. A board pools reads by index. A supplied decoder computes parity if all indices are present, otherwise guesses. The common success reward updates each learner's selected value with learning rate 0.14 and exploration probability 0.10. Stable teams, random regrouping every trial and isolated one-bit prediction train for 360 rounds. No initial role allocation is provided.

Frozen evaluation enumerates every input and both possible fallback guesses. **Effect** compares original team accuracy to 128 random reassignments of the same final role choices. This holds the role histogram and number of reads fixed. Other metrics include complete coverage, role persistence against the two previous snapshots, isolated accuracy, and regrouped learners scored in index-order trios. Group formation, shared memory and parity computation are programmed. Only specialization within that scaffold can be attributed to experience. A stronger test would let agents choose, leave and rebuild partnerships.

## EXP-009 · Environmental adaptation

Three permutations over eight inputs change at an unannounced trial drawn uniformly from indices 96 through 128. Every successor changes. Compare accumulating evidence, a reset after at least three misses among the last five repeated-pair trials, and an oracle reset at the change. A stationary replay checks false alarms. The detector acts after the triggering prediction and retains the current labeled transition. Delay includes the triggering trial and is capped at 96. Consult the detection indicator for censoring.

**Effect** is detector minus continuous table accuracy over 96 post-change examples. The detector is provided and fitted to abrupt, deterministic changes. Gradual drift and noise can invalidate it.

A separate stationary probe gives twelve contexts, each with sixteen decisions, two unknown constant arms and one independent uniform four-symbol arm. Policies compare passive first-arm observation, random choice, least-visited novelty, latest predictive error, positive decrease of successive errors on that arm, and exact one-step information gain. Error is one minus predictive probability of the observed outcome. Prior weight is uniform over four constant laws and a noise law. For each arm, gain in bits is predictive entropy minus twice the posterior probability of noise. `noise_*` measures visits to the noisy arm and `coverage_*` counts the fraction of 24 deterministic context-action pairs visited. This finite prior is distinct from the engine's Dirichlet objective. It gives the learner an explicit noise hypothesis. [Jarrett et al.](https://proceedings.mlr.press/v202/jarrett23a/jarrett23a.pdf) and [recent learning-progress work](https://proceedings.iclr.cc/paper_files/paper/2026/hash/803b9c4a8e4784072fdd791c54d614e2-Abstract-Conference.html) motivate the comparison. The simple progress heuristic does not reproduce their neural mechanisms.

## EXP-010 · Constructive intelligence

A graph of 24 vertices contains a bidirectional cycle and a random outgoing edge per vertex. A planner answers shortest-path queries using breadth-first search. Of 96 training queries, each draws from six frequent pairs with probability 0.65, otherwise from all distinct-endpoint pairs. A controller proposes a shortcut if prior demand times current path-length savings reaches three. The validator checks simple primitive paths and enforces eight installed edges. Each build costs three actions and each edge traversal one. Planning CPU cost is outside this abstract ledger.

Freeze construction and test 128 paired queries with and without the installed edges, then shift the frequent set. **Effect** is mean traversals saved on the original demand distribution. Because extra edges cannot lengthen a shortest route, the effect cannot be negative. Use `stable_net_savings` and `shifted_net_savings` to include training and building costs, which can reverse the conclusion. Inspect stored path certificates and reuse before crediting an artifact. The builder, utility rule and search algorithm are supplied.
