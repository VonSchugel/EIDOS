# Using the local observatory

The observatory reads snapshots from the local server. Running a protocol in **Experiment Studio** leaves the open simulation at its current tick.

## Inspect a run

- In **Cosmos**, select a world to see its residents, law, stock and lifetime prediction scores. Select **Focus** for a larger view. In transition graphs, filled white nodes have residents. The cellular display instead shows recent bit rows, with the newest row at the bottom. A filled route arrow indicates an applied transfer in the displayed tick's recent events.
- **Run** advances the current simulation. The speed selector sets ticks per update. **Step** advances one tick. Press Escape to pause. The current request may complete before pausing takes effect.
- Drag the timeline back and press **Replay** to revisit saved history. Replay stops at the recorded head. Choose **Branch** to copy the visible frame and optionally intervene on a mutable world. Branches retain the parent’s learned state and cumulative measurements.
- **Research Archive** compares runs at the latest common tick up to the displayed frame. Check the source, initial configuration, parent and intervention before attributing a difference to one mechanism.

## Compare protocols

1. In **Experiment Studio**, choose a protocol and first seed. One seed gives a single saved observation. Two through eight seeds run in ascending order, one at a time, with the same treatment contrast applied at every seed.
2. Select **Run** in the protocol form. **Stop after current seed** preserves completed results. Leaving Studio during a batch also stops further submissions after the pending request. An incomplete batch has no automatic summary.
3. For a completed panel, read the stated contrast before interpreting its sign. Select a bar to see the corresponding seed. The center line marks zero. Bar lengths are scaled to the largest absolute effect in that panel. Use numeric values when comparing panels.
4. To reuse existing observations, go to **Research Archive**, filter by protocol and select two through eight distinct seeds from the same protocol revision and source. **Older** and **Newer** keep selections across groups of 50. Changing protocol filters clears them. **Analyze** uses stored observations. **Inspect** retrieves the full individual record.
5. Expand **All metrics** or **View record** for measurements beyond the highlighted contrast, including raw diagnostics when available.

The percentile interval resamples paired effects at the seed level. With very few seeds, intervals can be wide, deceptively narrow or degenerate. Treat these as pilot results. Choose the protocol and seeds before looking at outcomes. Selecting only successful seeds from the archive biases the estimate. Repeating a deterministic seed adds no independent evidence.

## Read the diagnostic views

**EXP-011 · Learned Graph Alignment** starts at zero anchors, the primary contrast. The anchor controls vary the number of supplied correspondences for the same pair of graphs. In the matrix, each row is a source node and each column a target node. A ring marks the true correspondence, a mint point a correct match, a coral point an incorrect assignment and gold a supplied anchor. A ring without a prediction in that row indicates abstention. Select a row or use **Inspect source** to compare observed successors. Missing edges appear as dashes. Compare learned transfer to the uniform and symbolic baselines as well as lookup. A high score can reflect useful hand-designed features.

**EXP-012 · Compositional Depth** compares adaptive and fixed depth per composition length. Filter by graph size. With all sizes selected, each query contributes equally to accuracy and mean adaptive depth. The update budget is matched over each size, so different lengths can consume different amounts. Expand control results to inspect shuffled depths, oracle timing, symbolic rules and ablations. The primary effect at the top still refers to the full seed.

**EXP-013 · Inheritance and Adaptation** shows inherited minus fresh performance by selection regime. Accuracy columns are percentages. The differences are fractions, so 0.1 means ten percentage points for accuracy. Diversity is the Gini–Simpson index over controller architectures. The hidden law changes after the final replacement, so the two regimes share that ancestry.

## Inspect an alignment channel

For a worked example, paste [the alignment specification](../examples/alignment.json) into **World Builder → Edit JSON**. Create the run and inspect tick 48. In the seed-640 example, the recorded transfer from Origin to Mirror contains eight hints at this tick. Later transfers can shrink as Mirror collects its own observations.

In **World Builder**, configure two worlds of equal size with at least four symbols and a table learner in each. **Survey** exploration probes operation 0 first, then 1 and 2. It relies on operation 0 spanning the states. Add a directed **alignment** channel between the worlds, choose a period and create a run. Filter **Interactions** by alignment and expand the event to see accepted hints or the reason for abstention. These hints are inferred from observed support operations. They do not supply true correspondences. A delivery record alone cannot establish successful transfer.
