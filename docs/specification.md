# Building and connecting worlds

Use World Builder to edit a founding configuration and create a separate run. **Edit JSON** exposes the full specification. Paste a complete object and choose **Create run** to submit it. Returning to the form discards unsubmitted text edits. The builder starts from the original declaration. Use **Branch** to retain acquired weights and current world state.

## Minimal example

```json
{
  "seed": 41,
  "worlds": [
    {
      "id": "Ring",
      "kind": "algebraic",
      "size": 4,
      "entities": ["table", "latent"],
      "labels": [3, 0, 2, 1],
      "depth": 5,
      "policy": "novelty",
      "schedule": [{"tick": 20, "law": 1}]
    }
  ]
}
```

Here the first action advances one element around a four-cycle until tick 20. The next law advances two elements. The learner sees a permutation of those elements. Check a claim of periodicity by composing transitions from every start state. Once the law changes, a two-step return succeeds. Neither the task nor the display announces that fact to a controller.

## Schema

An object contains a required integer `seed` from 0 to 2147483647, required `worlds`, optional `channels` and optional `evolution`. A world requires an ASCII `id` beginning with a letter and followed by up to 23 letters, digits, underscores or hyphens, its `kind` and a list of founding `entities`. Each resident is a named controller, normally random, fsm, table or latent. All members start with the same world-level settings, which can diverge through mutation. Use a new seed for a new independent trial.

| World field | Default and permitted meaning |
|---|---|
| size | 8. Integer 2–64. Logical and causal bit vectors require a power of two. |
| law | 0. Integer 0–255. Interpretation depends on substrate. Some values produce equivalent dynamics. |
| labels | Identity permutation. Supply each integer 0 through size−1 exactly once in raw-state order. |
| rules | Empty. Optional size × 3 transition table of integer successors, one column per action, for algebraic or graph worlds. |
| initial, boundary | Empty initial array samples binary cells from the world stream. Supply exactly size bits for a fixed beginning. Wrap is the default, fixed uses zero exterior cells. |
| period | 1. World decisions occur on divisible ticks, subject to parent clock admission. |
| stock, energy, recharge | 40 shared units, 32 per resident, 3 replenished each active tick. Each setting accepts 0–4096. |
| depth, adaptive | Maximum internal iterations 1–16, default 3. Adaptive halting is enabled by default for latent controllers. |
| policy | random, passive, novelty, progress, information or survey. Passive always chooses action 0. Survey probes actions in order using action 0 to reach unseen pairs. It needs a spanning first cycle and recorded visits for reliable coverage. The FSM has its own deterministic default choice. |
| learning, objective | Learning defaults on. Latent derivative defaults to squared, with huber available. A learning freeze leaves transient state and communication active. |
| mixed | False. Enables local previous-action messages in a shuffled ring. The built-in receiver rule is programmed. |
| noise, drift | Each defaults to 0. Probabilities in [0,1] per executed transition and per global tick respectively. Drift flips one of eight law bits uniformly. |
| mutable | True. False blocks law drift, schedules, manual interventions, constructive edits and incoming structural or causal modifications. Normal state transitions still happen. |
| schedule | Empty. Up to 64 records with tick and law, strictly increasing by tick. Scheduled law wins over same-tick drift. Channels run next. |

The evolution object contains `mode` (off, objective, novelty or quality_diversity), `interval` (2–4096, default 32), `inherit` (default false) and `assortative` (default false). See [selection and inheritance](entities.md).

## Ten finite substrates

Each step accepts actions 0, 1 or 2. Unless otherwise stated, x denotes a resident's decoded state, n the alphabet size and L the hidden law. The displayed graph uses raw state indices. Resident fields show encoded observations.

| Name | Actions and shared structure |
|---|---|
| algebraic | Add d, subtract d, negate modulo n, with d = 1 + L mod (n−1). A custom table replaces these laws. |
| relational | Directed cycle with reverse and seeded shortcut at each vertex, or custom rows. Select column (action + L) mod 3. |
| logical | Bit-set of facts. Assert one fact, apply parallel cyclic successor implications once, or retract that fact. L selects the fact. This fragment has no general proof search. |
| computational | One bounded register. Shift left and inject L's low bit, shift right, or XOR with L. Reduce modulo n. No arbitrary instructions. |
| cellular | Shared binary line with an elementary three-neighbor rule L. A resident's new address is x + action − 1 + old bit at x modulo n. Action 1 also toggles the addressed cell before synchronous update. Duplicate flips cancel. |
| combinatorial | Swap the bit at L modulo word width with a bit one, two or three positions away. An out-of-range result is rejected by retaining the original word. Preserves Hamming weight. |
| causal | Flip a selected bit, then recompute downstream bits in a directed chain from their predecessor XOR a law bit. Only the first three intervention positions are addressable. |
| resource | Accumulate one token if stock exceeds L, spend one token or halve the register. Spending a positive token deposits one unit back to shared stock if there is room. |
| information | Subtract L, add L, or draw a uniform symbol. The graph omits the stochastic third action. |
| constructive | Graph traversal plus action 2 proposes redirecting the current node's shortcut through the old destination's first edge. Valid indices follow from the checked table. Edits apply in logged order after moves. |

## Directed permissions

Each declared channel has a source ID, target ID, kind and optional period (1–4096). Self-links and duplicate directed links of one kind are rejected. No channel is inferred. A period of 3 fires at global ticks 3, 6, 9 and so on. Both ends of a transfer refer to population slot order, outside the shuffled resource queue.

| Channel | Effect at a scheduled barrier |
|---|---|
| information | Broadcast the first sender's observable symbol modulo destination size. An optional map gives one target symbol or null per source symbol. Null drops that message. A many-to-one mapping is explicitly lossy. |
| resource | Move one unit of common stock if the source has capacity to give and the destination has room. |
| migration | Move the last resident with memory and energy intact. Equal alphabets required. At least one source resident must remain. The destination can hold at most 32. |
| educational | Copy the first compatible learned table or latent readout and gains between equal alphabets. No hidden alignment service. |
| alignment | Use the first table controller on each side and equal alphabet sizes of at least four. Infer a partial correspondence from observed actions 0 and 1. Replace prior hints with predictions for unseen action 2 pairs. See [matching and abstention](alignment.md). |
| structural | Copy one graph row indexed by the sender's first observation into a mutable graph with the same alphabet. |
| causal | Add the sender's first observation to the mutable destination law modulo 256. |
| evolutionary | Replace the last destination slot with a fresh instance of the first sender's genome. Retain slot energy and observation. Equal alphabets required. |
| hierarchical | Admit a child's clock on a scheduled pulse when its first parent resident's observation is even and the parent is active. One parent per child and no cycles. This is clock gating only. |

## Construct configurations by transformation

The [example ecology](../examples/ecology.json) combines four worlds and the original eight channel types. Its [isolation edits](../examples/isolate.json) remove links without changing local declarations. The [alignment example](../examples/alignment.json) demonstrates the ninth channel. The following commands compare the ecology simulations. Record all output run IDs. A comparison of one seed is descriptive.

```powershell
python -m eidos simulate --config examples/ecology.json --steps 256
python -m eidos simulate --config examples/ecology.json --edits examples/isolate.json --steps 256
```

An edit file is an ordered JSON array of at most 32 operations. Each intermediate specification must validate. Example edits on the default configuration follow.

```json
[
  {"op":"isolate","world":"Nexus"},
  {"op":"clone","world":"Nexus","as":"Twin"},
  {"op":"merge","world":"Twin","into":"Nexus"},
  {"op":"modify","world":"Nexus","set":{"law":12}},
  {"op":"remove","world":"Lattice"},
  {"op":"connect","channel":{"source":"Nexus","target":"Cayley","kind":"information","period":4}}
]
```

Cloning fixes generated cell bits or graph rows and starts new identity-specific random streams. Merging pools founders in one environment only when both worlds are isolated and identical apart from ID and population. It does not add a second pool of stock. These transformations apply before tick zero. For live counterfactuals use the archive, which preserves learned state at a fork and supports changes to law, stock, recharge, noise and learning.
