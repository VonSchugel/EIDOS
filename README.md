# EIDOS

**A local research laboratory for finite abstract worlds, learning and evolution**

Version 0.2.0 · 12 December 2026 · Python standard library · CPU only

[Explore 192 new trials offline](results/stage2.html) · [Read the stage two report](results/STAGE2.md) · [Explore the 320 original trials](results/explore.html) · [See the roadmap](docs/roadmap.md)

EIDOS tests what computational entities can acquire from structured interaction. It runs on the measured Latitude without a GPU, hosted inference, language corpus, account, package download or internet connection. The first pilot found that perfect recall could coexist with poor generalization. This release tests three possible ways forward. A small matcher transferred an unseen operation across relabeled worlds, but exhaustive search did better. Adaptive depth helped when trained on a timing cue. Inheriting experience impaired retention after a change in the rules. These are bounded results on synthetic tasks.

![Cosmos at tick 48, seed 17](docs/observatory.png)

## Start locally

**To explore the new results**, extract the ZIP and double-click **Explore stage 2.cmd** on Windows. It creates a writable copy of the saved archive on first launch and reuses it thereafter on port 8766. In **Research Archive**, open EXP-011 and inspect the correspondence matrix. In **Cosmos**, compare runs 1 and 2 at tick 48 and inspect the alignment event in run 2. [Walk through all three experiments](docs/observatory.md). The standalone [results viewer](results/stage2.html) also works directly from a browser without running Python.

On Windows, extract the ZIP to a writable folder and double-click **Start EIDOS.cmd**. The launcher uses the Python on PATH, starts the local service and opens the observatory in your default browser. Keep the terminal open. The equivalent command from the directory containing this file is

```powershell
python -m eidos serve --open
```

The manual address is [127.0.0.1 on port 8765](http://127.0.0.1:8765/). For a busy port, use `python -m eidos serve --port 8766 --open`. Stop with **End session** or Ctrl+C. Closing the browser pauses new requests while the local process remains available. There is no unattended simulation loop. The browser requests real engine steps.

Use a maintained Python 3.12 or newer when available. Tested on this Windows computer with Python 3.9.13 and 3.12.14. A current browser with JavaScript is required for the graphical interface. The included source runs directly. The optional wheel installs the engine and observatory only. To install it into a separate environment from the directory containing the wheel, run

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install --no-index .\eidos_local_lab-0.2.0-py3-none-any.whl
.\.venv\Scripts\python -m eidos serve --open
```

The first launch on an empty archive executes 48 real ticks for seed 17, three worlds, twelve residents and niche selection. It then pauses. Later launches open the most recently created run. The default database is `eidos.sqlite3` in the working directory. Copy it while the service is stopped to preserve a complete working archive. The bundled pilot under results is separate. For a disposable session, run `python -m eidos --db :memory: serve --open`.

## First investigation

1. In **Cosmos**, select a world or focus on its internal structure. Light nodes on the graph mark occupancy. Lattice displays recent binary cell rows. Select **Step** or **Run** to advance. The speed selector sets ticks per request.
2. Open **Entity Laboratory** to inspect a resident. In **Latent**, examine the real internal steps, code prediction and [trajectory](docs/latent.png). The projection axes are refitted separately for each trajectory.
3. In **Evolution**, inspect parentage and replacements. In **Interactions**, inspect the recorded exchange and its payload. The default signal decoder is supplied by the system. EXP-004 separately tests whether learners can acquire a convention.
4. Scrub Cosmos to an earlier tick. Run replays to the recorded boundary. Use **Branch** to make an independent continuation at that point, optionally changing one law, stock level, recharge rate, noise probability or learning setting. Advance the branch, then compare at a shared tick in **Research Archive**.
5. Use **World Builder** to start a fresh configuration. Its JSON mode accepts the [ecology example](examples/ecology.json) or the [transfer example](examples/alignment.json). In **Experiment Studio**, select EXP-001 through EXP-013, set a starting seed and run one to eight trials. Each protocol has its own configuration, separate from the open Cosmos.

## Command line

Run from this directory. A new database name keeps the example IDs below predictable. The PowerShell JSON example assumes modern PowerShell. The interface also supports interventions without shell quoting.

```powershell
python -m eidos --db trial.sqlite3 simulate --config examples/ecology.json --steps 256
python -m eidos --db trial.sqlite3 branch 1 128 --changes '{"world":"Atlas","learning":false}' --steps 128
python -m eidos --db trial.sqlite3 verify 1
python -m eidos --db trial.sqlite3 verify 2
python -m eidos --db trial.sqlite3 export 1 trial.jsonl
python -I audit.py trial.jsonl
python -m eidos --db trial.sqlite3 serve --open
```

To inspect the bundled parent and branch without editing the evidence, copy their archive first.

```powershell
Copy-Item -LiteralPath .\results\pilot.sqlite3 -Destination .\inspection.sqlite3
python -m eidos --db inspection.sqlite3 serve --open
```

Run a single protocol, a fresh panel, or the exact published panel. The pilot command stores full results in SQLite and writes the summary only to an unused path. Up to four local worker processes can execute independent trials. One worker is the default. A complete replication recomputes all per-seed digests and summary values.

```powershell
python -m eidos study EXP-004 --seed 153
python -m eidos --db fresh.sqlite3 pilot stage2 --seed 7100 --repeats 64 --workers 3 --out fresh.json
python -m eidos --db fresh.sqlite3 show 1
python -m eidos --db fresh.sqlite3 summary 1 2 3
python -I audit_studies.py results/stage2.sqlite3 results/stage2.json
python -m eidos replicate results/stage2.json --workers 3
python -m eidos pilot all --seed 5200 --repeats 16 --workers 2 --out new-pilot.json
python -m eidos replicate results/pilot.json --workers 2
python -m eidos benchmark
python -m unittest discover -s tests -v
```

## What the experiments measure

| ID | Question | Primary comparison |
|---|---|---|
| EXP-001 | Can a predictor compose unknown transformations? | Latent and table predictors on withheld inputs, with symbolic and random controls |
| EXP-002 | Does adaptive depth help? | Same weights and equal total internal steps, fixed and adaptive |
| EXP-003 | Does selection improve prediction? | Replacement and lifetime learning, plus inheritance and diversity variants |
| EXP-004 | Does a receiver actually use a learned signal? | Frozen partners with paired and disrupted messages |
| EXP-005 | What transfers across relabeling? | Aligned, raw and fresh table and latent models |
| EXP-006 | Does a permitted link alter behavior? | Scheduled agreement in connected and isolated worlds |
| EXP-007 | What changes when the opponent evolves? | Strategy turnover under evolving and frozen opponents |
| EXP-008 | Do residents learn complementary roles? | Stable and reassigned partners with identical learned policies |
| EXP-009 | Can a system adapt after a hidden change? | Reset and cumulative prediction plus a noise-attraction probe |
| EXP-010 | Do persistent graph shortcuts help? | Paired routes with saved and erased artifacts |
| [EXP-011](docs/alignment.md) | Can observed structure align larger worlds? | Learned, symbolic, fixed, raw and shuffled correspondences on a withheld operation |
| [EXP-012](docs/composition.md) | When does adaptive depth help composition? | Shared weights and matched work, with shuffled timing and oracle controls |
| [EXP-013](docs/inheritance.md) | Does acquired experience survive a law change? | Age-matched replacement with and without copying, plus a fixed-ancestry control |

## Technical reading

* [Research landscape and evaluation commitments](docs/research.md)
* [Architecture, decision records, safety and extension points](docs/architecture.md)
* [Configuration reference, world rules and permission semantics](docs/specification.md)
* [Entities, recurrence, learning objectives and selection](docs/entities.md)
* [Experimental methods and scientific limits](docs/experiments.md)
* [Standalone audit and what it verifies](docs/audit.md)
* [Frozen evaluation plan](docs/stage2-plan.md) and [independent study checks](docs/study-audit.md)
* [Observatory and archive guide](docs/observatory.md)
* [Pilot results, performance and failure record](results/REPORT.md)
* [Phase coverage and next research priorities](docs/roadmap.md)

The interactive kernel supports 1–8 finite worlds, up to 64 residents, three actions per decision and at most 4096 ticks per run. Parts of the social and transfer studies use purpose-built controlled loops. Only live Cosmos runs have branchable histories. Environmental drift, validated edits and clock hierarchy are available. Autonomous creation of subordinate worlds, spontaneous institutions and a general architecture for unbounded evolution remain unproven. Use trusted local archives and host extensions only.
