# Second-stage evaluation plan • 12 December 2026

This plan is frozen locally before evaluating the reserved panel. It extends the first [roadmap](roadmap.md). It is an internal design record, without external preregistration.

## Common rules

Use all 64 seeds from 7100 through 7163 for each of EXP-011, 012 and 013. The earlier pilot used 4100–4131. Use no optional stopping, tuning or exclusions on this panel. Retain missing edges, ambiguous and unsuccessful trials. A deterministic replay checks reproducibility. It does not increase the sample size. If an implementation error changes an outcome, document it and use a fresh panel for subsequent confirmation.

Each primary outcome is a within-seed accuracy difference. Report the mean, seed-level spread, signs and a 95% descriptive percentile interval from 4,000 paired-seed bootstrap draws with RNG seed 8128. A primary contrast is paired before resampling. Secondary contrasts use the same procedure. Intervals describe variation over these generators and seeds with a fixed experimental design. No family-wise claims or model-agnostic conclusions. The trial count is a bounded CPU allocation, without a formal power calculation.

## Decision rules

**011 · Learned graph alignment.** Primary contrast is learned minus persistence lookup accuracy on the entire unseen third operation, with zero anchors. The calibration graphs have 8, 10 and 12 nodes and independent shortcuts. Test graphs have 24 nodes and clustered shortcuts. Use the fixed calibration set, no fine-tuning on the test world. The score includes abstentions, which fall back to persistence.

Require a lower 95% bound above +0.05 against lookup. Also require the upper 95% bound for the learned advantage to fall below +0.05 under an independent target operation and under unrelated visible shortcuts. Unanchored, shortcut-free cycles must yield full abstention. Compare against fixed feature weights, shuffled supervision and exhaustive rotation search. A gain over lookup alone cannot justify preferring learning to the symbolic algorithm. No claim that the four structural features were discovered. One and three anchors are diagnostics because a single anchor resolves a directed cycle.

**012 · Compositional depth.** Primary contrast is adaptive minus fixed-five accuracy. The arms share weights, the total recurrence count at each size and the number of transition slots. Require a lower 95% bound above +0.05, an advantage over shuffled allocation and positive mean gain on longer words in larger worlds before recommending follow-up on adaptive depth. Compare against an oracle end time, shuffled timing cues and the untrained pointer. Record CPU time separately. A reliable effect here may depend entirely on supervised sensors. It does not refute the original result on one-step prediction.

**013 · Experience inheritance.** Primary contrast is objective selection with versus without acquired experience on the six permanently withheld pairs after a law shift. Do not promote inheritance to a default unless the lower 95% bound exceeds +0.05 and there is no evidence of reduced diversity or worse delayed accuracy in either law regime. Report age-matched neutral and niche replacement, final-birth-only copying with fixed ancestry, delayed probes, and the older continuous-learning reference. Comparisons matched by external action count can consume different internal work.

## Results to keep

Save all records including traces, per-seed digests, trial-level and aggregate diagnostics. Audit the arithmetic independently of model execution. Verify the original panel and archive separately. Measure live transfer on paired worlds with the policy and all founding settings held constant except channel permission. That example illustrates operation and has no role in estimating the three primary effects.
