# What transfers when a world changes?

**EIDOS 0.2.0 · 12 December 2026 · Three paired studies on the Dell Latitude 5410**

[Explore individual seeds](stage2.html) · [Evaluation plan](../docs/stage2-plan.md) · [Summary and digests](stage2.json) · [Complete SQLite archive](stage2.sqlite3) · [Original pilot](REPORT.md)

The clearest result is a limit on what we should credit to learning. With no supplied label matches, the trained matcher transferred an unseen operation at **92.06% accuracy**. Fixed structural features with simple weights already reached **88.54%**. Exact search over the allowed rotations solved every instance. The choice of representation did most of the work.

## Primary results

Each row covers 64 seeds. The effect is treatment accuracy minus control accuracy, in percentage points (pp). Means and differences are rounded independently. Signs count positive, tied and negative effects across seeds.

| Experiment | Treatment | Control | Mean effect and 95% interval (pp) | Seed SD (pp) | Signs + / = / − |
|---|---:|---:|---:|---:|---:|
| 011 · Unseen operation, no anchors | Learned 92.06% | Persistence 4.43% | +87.63 [85.03, 90.10] | 10.52 | 64 / 0 / 0 |
| 012 · Composition endpoint | Adaptive 49.93% | Fixed five 35.20% | +14.74 [13.94, 15.55] | 3.25 | 64 / 0 / 0 |
| 013 · Unseen pairs after law shift | Inherited 11.65% | Fresh 12.70% | −1.04 [−2.86, 0.75] | 7.25 | 18 / 21 / 25 |

We froze the [plan](../docs/stage2-plan.md) locally before the reserved evaluation. The plan was not externally preregistered. All seeds 7100–7163 appear in each protocol. No run was excluded. Intervals resample the paired seed differences 4,000 times with RNG seed 8128. The same seed numbers across protocols do not constitute a single pooled sample. Queries, individuals, related arms and repeat executions are dependent. The intervals describe these generators and this fixed design. No multiplicity correction, independent laboratory replication or formal power calculation was performed.

## 011 · Transfer without a supplied dictionary

The [matcher](../docs/alignment.md) fits four weights on 30 smaller synthetic graph pairs with known correspondence. Test graphs have 24 nodes, clustered shortcuts, six hidden and three corrupted target shortcuts. The entire target operation being predicted is withheld. On both sides, a visible directed cycle remains intact. Queries lacking an assigned endpoint revert to persistence and stay in the denominator.

* The model assigned 95.96% of nodes, correctly matched 95.90% of all nodes and covered 92.12% of queries. Raw label transfer scored 4.75%. Shuffled calibration labels gave 4.88%.
* The learned advantage over fixed weights was +3.52 pp [2.02, 5.21]. Against exhaustive search at 100% it was −7.94 pp [−10.29, −5.73]. With one or three supplied matches, learned and symbolic transfer both reached 100%. One known correspondence fixes the rotation.
* With an independent target operation the advantage over persistence fell to +0.33 pp [−1.11, 1.82]. With unrelated shortcuts it was +0.39 pp [−0.07, 0.85]. The matcher abstained on every unanchored, shortcut-free cycle.

**Decision.** The planned lower bound of +5 pp over persistence, upper bounds below +5 pp on both destroyed relationships and full abstention criterion were met. Keep exhaustive search as the reference for this family. Test partial graphs without complete cycles before recommending a learned adapter for general worlds. This task supplies a structural prior absent from the first pilot's composition test.

### Replay a controlled transfer

Launch **Explore stage 2.cmd**. Runs 1 and 2 use the same seed, observations, survey policy and laws. Only run 2 allows the alignment channel. Both stop at tick 108. The slower Mirror world receives two hints at tick 30 and eight at tick 48. Inspect the mapping and hints in **Interactions**. Its first encounters with the eight distinct action 2 inputs occurred between ticks 63 and 96. With the channel open all eight forecasts were correct. The isolated table missed all eight. The actions and observed successors agreed between runs.

Across both worlds, 104 of 144 forecasts were correct in run 2 versus 96 of 144 in run 1. The example deliberately uses a permutation with no fixed points, which makes persistence fail on every new third-operation pair. It illustrates the mechanism and is excluded from the study estimates. The event auditor reconstructed all 288 noiseless successors across both runs and checked 18 scheduled transfers.

## 012 · Allocating recurrent computation

The [pointer model](../docs/composition.md) learns glyph routing from endpoints and a stopping rule from labeled end times. Its 15 parameters are shared across inference conditions. Each seed has 144 evaluation queries, crossing three graph sizes with four composition lengths and two generator families. One eighth of primitive rows are hidden. Each neural condition spends 720 recurrent updates and examines 40,320 transition slots per seed. The fixed arm can retain an earlier candidate.

* Shuffling adaptive allocations across queries scored 40.55%. Adaptive allocation gained +9.39 pp [8.58, 10.19] over this control.
* On longer words in larger worlds, lengths 6 or 8 and sizes 16 or 32, adaptive accuracy was 34.83% versus 3.68% fixed. The difference was +31.15 pp [29.20, 33.14].
* The executed adaptive depth matched the endpoint on 85.35% of queries. Shuffling timing cues reduced accuracy to 16.16%. Oracle timing and the symbolic control both reached 54.63%. Untrained routing scored 13.62% and the rewired control 7.49%. Only 52.88% of correct paths were fully visible. This coverage is descriptive, since a wrong path may still hit the right answer.

**Decision.** The gain cleared the planned +5 pp lower bound and the shuffled and extrapolation checks. Continue with a cue-free study. The present result shows the value of trained timing information under a shared budget. The supplied pointer update and supervised cue prevent attributing this gain to spontaneous judgment of task difficulty.

## 013 · When old experience interferes

The [inheritance study](../docs/inheritance.md) crosses three selection methods with copying enabled or disabled. It includes continuous learning and two final-birth controls. All treatments receive 576 training prompts per seed. Full replacement equalizes age at 18 in the selection arms. Continuous learners reach 72 and serve only as context. After the last birth one branch keeps its law and another changes all successors. All six test pairs stay excluded from training throughout the lineage. Evolution does not continue after this change.

* With objective selection, copying failed to improve the primary held-out outcome. On familiar pairs tested after a delay, stable laws favored copying by +18.39 pp [13.41, 23.70], with accuracies of 84.21% versus 65.82%. Under changed laws the same contrast reversed to −48.05 pp [−54.69, −41.41], with accuracies of 17.32% versus 65.36%.
* With identical ancestry and copying confined to the last birth, the shifted delayed contrast was still −16.67 pp [−21.13, −12.37]. The shifted held-out difference was −0.68 pp [−1.43, 0.07]. Thus, earlier differences in parent choice cannot explain the entire familiar-pair penalty.
* Mean architecture diversity, measured by the Gini–Simpson index, was 0.414 with copying and 0.486 without it. Architecture frequencies are a limited measure of diversity. The two shifted arms averaged 1,032 and 923 training steps respectively. Their interaction counts were matched, while computational cost differed.

**Decision.** Keep acquired-state inheritance opt-in. The primary interval did not reach the threshold and both retention under change and diversity worsened. Separate table votes from latent parameters, vary shift size and allow later generations before generalizing this finding.

## Performance and verification

[Timing observations](stage2-timing.json) were collected on a Latitude 5410 with an Intel Core i7-10810U, 12 logical processors and approximately 16 GB RAM, running Windows and Python 3.9.13. Median warm single-process wall times for five separate seeds 871–875 were 14.95 ms, 124.41 ms and 237.55 ms for EXP-011, 012 and 013 respectively. The [timing script](../profile_stage2.py) also alternated six blocks per arm. Inference on 144 prepared queries took a median 10.78 ms adaptive and 10.91 ms fixed. Mean CPU measurements were 11.46 and 10.42 ms respectively. Clock granularity and run variation preclude a speed or equivalence claim. Inference timings exclude generation, fitting, scoring, storage and rendering.

The archived panel ran with three workers under Python 3.9.13. All 192 results and summaries reproduced under Python 3.12.14 on the same machine. The separate [study auditor](../docs/study-audit.md) checked 4,608 alignment queries across anchor conditions, 9,216 composition trials and 49,152 inheritance forecasts. It independently verified the three primary differences and intervals from the records. It does not refit models or independently recompute secondary interval endpoints. All 320 earlier studies reproduced with this engine. The original archive has an earlier source fingerprint as expected.

### Reproduce from the extracted folder

Use unused output filenames. The first three commands audit or recompute the supplied evidence. The next two create and check an independent local copy. Reusing the reserved seeds is verification only. A new design needs new evaluation seeds.

```powershell
python -I audit_studies.py results/stage2.sqlite3 results/stage2.json
python -m eidos replicate results/stage2.json --workers 3
python -m eidos replicate results/pilot.json --workers 3
python -m eidos --db repeat.sqlite3 pilot stage2 --seed 7100 --repeats 64 --workers 3 --out repeat.json
python -I audit_studies.py repeat.sqlite3 repeat.json
python -m unittest discover -s tests
python profile_stage2.py
```

For the live example use a copy of the evidence. The launcher creates this working database automatically. Close the server before exporting.

```powershell
python -m eidos --db stage2-work.sqlite3 verify 2
python -m eidos --db stage2-work.sqlite3 export 2 connected.jsonl
python -I audit.py connected.jsonl
```

The [source fingerprint](stage2.json) covers the Python package. It excludes browser assets and helper scripts. The [viewer generator](../report_stage2.py) checks record digests before embedding per-seed metrics. Preserve the full release for future comparisons. See the [research roadmap](../docs/roadmap.md) for proposed falsification tests.
