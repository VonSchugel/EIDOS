# Checking a run independently

The standalone [auditor](../audit.py) reads a JSON Lines export one frame at a time. It imports only Python's standard library. It does not load the simulation package, execute any exported code or write to the archive.

From the project directory, use a new SQLite filename and an unused export filename. Replace 1 with the run number printed by the simulation if needed.

```powershell
python -m eidos --db trial.sqlite3 simulate --seed 17 --steps 64
python -m eidos --db trial.sqlite3 verify 1
python -m eidos --db trial.sqlite3 export 1 trial.jsonl
python -I audit.py trial.jsonl
```

The simulator's `verify` command replays the archived run and checks stored state hashes, metrics and events. The separate auditor checks consequences of the published rules without calling the engine. The `-I` flag isolates the Python import path. A failing audit exits with a nonzero status and gives the first problematic line. Inspect that frame and compare it with the original archive before interpreting any result.

## What the counters mean

* `frames` includes the initial boundary and all subsequent ticks, in order. The header contains the effective initial law and noise for each world. This matters for branches with ancestral interventions.
* `actions_checked` counts action events in this export. Each event must have a valid action, observation, prediction, target, optional signal, one to sixteen internal steps and a correct hit flag. An actor may act or idle at most once per tick.
* `internal_steps` accumulates executed steps. The auditor compares the sum for each tick against its compute metric.
* `hits` and `trials` are cumulative. On branches they include `inherited_hits` and `inherited_trials` from the parent. These initial counts are range-checked inputs. Every later hit, trial and accuracy value is recomputed from the outcome events. The fork frame's historical compute count contributes no new work.
* `channel_events` counts every cross-world attempt, including denied transfers and unmapped symbols. Each directed channel must occur exactly on its declared ticks in configuration order. The auditor checks information mappings and tracks causal changes to the receiving world's law.
* `algebraic_checked` counts independently recomputed successors in noiseless algebraic worlds. The checker inverts observation permutations, applies the law or declarative transition table, and re-encodes the successor. It tracks one-bit law drift, scheduled law changes and causal channel effects in event order. The optional `--skip-transitions` switch disables this check for diagnostic comparisons.

## Interpretation limits

A passing audit establishes internal consistency within this scope. The auditor cannot authenticate the author or rule out coordinated edits to a header and its events. It does not replay random draws, policy choices, training, eligibility for individual resource grants or the hidden states of other world types. It checks the scheduled attempt for all nine built-in channels. Additional checks cover information adapters, causal law updates and alignment payloads. For alignment it verifies sizes, counts, injective assignments and hint endpoints. It cannot tell whether a mapping was learned correctly from past votes. The [study auditor](study-audit.md) separately checks saved experimental outcomes. Experimental extensions with other event types need matching auditing rules.

Audit the parent separately to inspect behavior before a fork. A branch export alone lacks its parent's hidden state. The auditor checks the declared fork interventions and subsequent increments. For a controlled comparison preserve all parent exports, the SQLite archive, the source revision and the Python version.

Run `python -m unittest discover -s tests -p test_audit.py` to exercise clean exports, branches, permutations, drift, all channel types, malformed files and deliberate corruption of events and counters. The tests also change a target and prediction together to preserve the hit count. The independent successor check catches that edit.
