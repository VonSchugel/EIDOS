# Independent checks of stage two outcomes

[audit_studies.py](../audit_studies.py) checks the saved study records and their panel report using the Python standard library alone. It reads a closed SQLite archive in immutable, read-only mode and writes its answer to standard output. The `-I` flag isolates the Python import path.

From the repository root, check the supplied panel or name a subset after the two file paths.

```powershell
python -I audit_studies.py results/stage2.sqlite3 results/stage2.json
python -I audit_studies.py results/stage2.sqlite3 results/stage2.json EXP-012 EXP-013
```

Use a completed, closed archive. A nonempty SQLite journal or write-ahead log can contain pending state, so the checker refuses that input. A nonzero exit status indicates an inconsistency or unreadable input. The first error identifies the protocol and seed when available.

## What the checker reconstructs

For each requested protocol, the report specifies the seed list and expected SHA-256 digests. The auditor looks up the matching protocol and seed, drops the top-level archive fields `created`, `source`, `eidos` and `id`, and hashes compact, key-sorted JSON. A matching record is required for each distinct seed. Other protocols, unrelated seeds and extra executions do not increase the sample size. If multiple revisions exist for a seed, the digest identifies the requested revision.

| Protocol | Independent computation | Scored cases per seed |
|---|---|---:|
| EXP-011 | Conjugate the third operation by the saved correspondence to check the targets. Transport each source edge whose two endpoints were mapped, use persistence elsewhere and verify all prediction vectors. The primary contrast is learned mapping minus persistence with zero anchors. | 72 queries across three anchor counts |
| EXP-012 | Compare endpoint predictions with targets on balanced sizes, word lengths and generator families. Check each method's updates and edge slots at each size, along with fixed depth, oracle lengths and the exact shuffled depth multiset. The primary contrast is adaptive minus fixed-five accuracy. | 144 trials with multiple answers per trial |
| EXP-013 | Verify disjoint training and held-out pairs, labels, uniform law change, cohort identities, ancestry, inheritance eligibility, ages and action counts. Rebuild all held-out targets and score every resident. The primary contrast is objective selection with copying minus fresh initialization under the shifted law. | 768 forecasts across 14 main conditions and two last-birth controls |

The checker compares each recomputed contrast with both the stored result and its report entry. It verifies the mean, median, sample standard deviation, positive and zero counts, and the primary percentile interval using the published 4,000 resamples and random seed 8128. It also checks metric means and the means of reported secondary contrasts. A win denotes a positive signed effect. Its interpretation depends on the outcome. Cases within a seed share data and are statistically dependent.

## Limits

These checks can detect an altered forecast, inconsistent summary, changed work allocation or reported overlap between training and test probes even if some edited records were rehashed. They cannot establish how the archive was originally produced or rule out coordinated fabrication. They do not refit models, inspect training-time information access, regenerate hidden compositions or independently derive every secondary metric from observations. Secondary interval endpoints and provenance metadata are outside this check. Full protocol replication and the simulation event audit address different questions.

The [tests](../tests/test_study_audit.py) create a small temporary synthetic panel and check that the auditor works with an isolated interpreter, preserves archive bytes, handles repeated archive rows and detects corrupted or deliberately rehashed outcomes.

```powershell
python -m unittest discover -s tests -p test_study_audit.py -v
```
