# EIDOS pilot • 12 December 2026

**The latent model fitted the training examples perfectly and failed the structural transfer test.** Its average score on the withheld composition inputs was 5.86%, against 13.28% for a lookup predictor. Giving the model an explicit alignment between two worlds changed its transfer performance substantially. The next experiment should test whether it can learn the alignment.

[Interactive results](explore.html) · [Machine-readable pilot](pilot.json) · [All 320 study records and two live runs](pilot.sqlite3) · [Performance measurements](benchmark.json) · [Protocol definitions](../docs/experiments.md)

## Evidence and interpretation

The experimental unit is one seeded trial with matched treatment and control arms. Each of ten protocols used seeds 4100–4131. The table shows the mean signed difference and a descriptive 95% percentile interval from 4,000 paired-seed resamples. Accuracy and agreement contrasts use percentage points (pp). The other rows use their own units. No tests of significance or family-wise correction were applied. These are exploratory results on finite tasks. Repeating the same seeds verifies the implementation and adds no independent evidence.

| Protocol | Contrast | Mean [interval] | What it establishes here |
|---|---|---|---|
| 001 · Structural discovery | Latent − table, withheld | −7.42 pp [−13.67, −1.95] | Neither predictor provides convincing evidence of composition. The symbolic comparator searched four supplied candidate programs and reached 100%. |
| 002 · Depth | Adaptive − fixed, same weights and total recurrent updates | +0.07 pp [−0.12, +0.26] | 28 of 32 seed contrasts tied. More flexible depth had no clear advantage. |
| 003 · Evolution | Objective selection − lifetime learning, final common panel | −3.06 pp [−5.49, −0.72] | Replacement without acquired parameters reduced accuracy on average. Selection also changed the age distribution. |
| 004 · Communication | Frozen paired accuracy − disrupted channel | +75.00 pp [+75.00, +75.00] | All 32 pairs solved the four-cue lookup task. Independent messages reduced success to 25%. The saturated interval describes these trials only. |
| 005 · Transfer | Aligned table − cold start, normalized area under the learning curve | +0.463 [0.453, 0.472] | A supplied anchor and complete cycle enabled the adapter to align labels. The learned correspondence was not inferred by the latent model. |
| 006 · Influence | Coupled − isolated, action agreement on transmission ticks | +66.34 pp [64.06, 68.33] | The common decoder forces synchrony. This checks that a declared channel has an effect. |
| 007 · Coevolution | Evolving − frozen opponent, strategy turnover | +0.122 [0.113, 0.129] | A changing opponent increased turnover under cyclic payoffs. This can reflect cycling. |
| 008 · Organization | Trained partners − shuffled partners, frozen parity accuracy | +36.29 pp [35.28, 37.21] | Learners chose complementary roles in preassigned groups. The board and parity algorithm were given. |
| 009 · Adaptation | Error-triggered reset − continuous accumulation, after a switch | +59.18 pp [57.42, 60.94] | Erasing stale counts helped after abrupt, complete changes. The detector is hand-coded. |
| 010 · Construction | Erased − retained, charged moves per future query | +1.286 [1.173, 1.400] | Validated shortcuts saved actions under recurring demand. The cost model omits planner CPU and uses a fixed construction heuristic. |

### Follow the negative results

* Both latent and tabular methods scored 100% on seen pairs in 001. The latent participation ratio rose from 8.68 to 9.45 even as unseen accuracy stayed low. On relabeled inputs excluding support-label collisions, scores were 7.59% and 13.68%. High feature variance is compatible with memorization. The symbolic control scored only 5.51% on changed compositions at size 17.
* In 002 the adaptive model changed the allocation for 44.0% of queries. The two primary arms each used 162 recurrent updates over three sizes. Average squared forecast error was 0.005 higher with adaptive halting. The models saw some test pairs during training and the halt rule was supplied.
* In 003, panel accuracy was 68.06% for learning alone, 65.00% with objective replacement, 33.79% for novelty, 61.91% for niche selection and 83.98% when compatible descendants inherited experience. Architecture diversity was 0.280 in the last condition versus 0.722 with learning alone. A neutral age-matched replacement control is needed.
* In 005 the aligned latent model reached 100% zero-shot accuracy on the two remaining operations, raw transfer 7.69%, and a fresh learner 6.97%. Under a changed target law the aligned score fell to 6.85%. The adapter accounts for the strong result. Test partial, corrupted and absent correspondences next.
* In the supplementary noise probe of 009, recent-error exploration spent 72.3% of its actions on an unpredictable source. Information-directed exploration spent 14.5%, learning progress 14.4%, and uniform exploration 33.7%. These particular priors include the correct noise model. This does not establish robustness to misspecification.

## Replay and independent checks

Two live trajectories supplement the studies. Run 1 is the [four-world ecology](../examples/ecology.json) for 256 ticks. Run 2 branches at tick 128 and disables learning in Atlas. Both end with 903 correct predictions, over 2,550 and 2,581 total actions respectively. The denominator changed because activity and resource allocation changed. A one-run comparison does not estimate the causal effect of learning.

Full replay matched both histories, including 257 parent frames and 129 branch frames. The [independent auditor](../audit.py) verified 2,550 parent actions, 398 channel events and 873 noiseless algebraic successors. It separately checked 987 new branch actions, 201 channel events and 257 algebraic successors. Hidden states in the other substrates use engine replay for verification.

## On-device performance

The measured computer was a Dell Latitude 5410, Intel Core i7-10810U, 6 physical cores and 12 logical processors, 16,760,946,688 bytes of physical RAM. The benchmark ran on Windows with Python 3.9.13, a single CPU process and no GPU. It used 12 entities in three worlds with quality-diversity selection every 32 ticks. It excluded network transport and browser rendering.

| Measure | Result |
|---|---|
| Median engine throughput, three 256-tick runs after 16 warmup ticks | 934.9 ticks/s |
| Timed single-tick SQLite commit and state view, 256 samples | 17.6 ms median, 32.8 ms p95, 97.3 ms maximum |
| Traced peak Python allocations during one batch | 0.682 MiB, excluding interpreter baseline, SQLite native memory and browser |
| Archive size for one batch | 1,359,872 bytes |
| Equivalence | All 2,808 actions produced matching final batch, interactive and replay state hashes |

The 100 ms p95 and 256 MiB traced-allocation pilot targets were met for this workload. A single benchmark does not guarantee consistent latency under contention. Increasing the world count, depth, table occupancy or stored history changes the workload.

## Verification record and failures

* All 70 tests passed separately on Windows Python 3.9.13 and 3.12.14. Both runtimes also reproduced all 320 final study digests and summary statistics, and both verified the two recorded trajectories. The wheel was built offline, installed into a clean target and passed all 70 tests on Python 3.9.13. No testing on another operating system or computer is claimed.
* Browser checks used local Chrome with desktop and narrow layouts. The walkthrough covered all eight workspaces, replay, branching, run comparison, protocol execution and archive retrieval. A final pass checked the learning loss, noise, drift, mating restriction, one-step advancement and server shutdown. The standalone results viewer rendered ten plots with 32 observations apiece.
* An early depth probe saturated. Training was shortened before the 32-seed panel and forecast error added. The new probe still has many ties. The recurrent threshold and coefficient were chosen on a separate small cyclic task.
* Non-power-of-two logical and causal worlds produced invalid bit states. The validator now rejects these sizes. Closure tests exercise every valid state and action for all built-ins at five representative law values.
* Replay across the two Python versions initially disagreed on neural weights at tick 16 despite equal hit counts. Explicit floating-point summation and a common sample-deviation formula fixed the observed discrepancies. The panel was regenerated and verified. Preserve the exact software for future work.
* The CLI initially parsed the run ID after the export path or fork tick. Regression tests now execute the documented order. A Windows connection reset on early rejection was addressed by reading bounded request bodies before responding. The End session request was corrected and the test server shut down through the interface.

## Reproduce

From the project directory, choose unused names for new reports and logs.

```powershell
python -m eidos replicate results/pilot.json --workers 2
python -m eidos --db results/pilot.sqlite3 verify 1
python -m eidos --db results/pilot.sqlite3 verify 2
python -m eidos --db results/pilot.sqlite3 export 1 run1.jsonl
python -I audit.py run1.jsonl
python -m eidos benchmark --out my-benchmark.json
python -m eidos --db my-pilot.sqlite3 pilot all --seed 4100 --repeats 32 --workers 3 --out my-pilot.json
```

Full rows are stored in SQLite in the studies table as JSON. Use an archive copy to explore or extend the bundled live trajectories. Running the server with a fresh default archive leaves the evidence files untouched.
