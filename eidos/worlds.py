"""Bounded finite worlds. All latent world state belongs to JSON records.

Trusted extensions may register a Dynamics instance. A declarative spec can
choose only from those implementations. No expression evaluator is involved.
"""
import hashlib
import random
from typing import NamedTuple


def stream(seed, *parts):
    """Isolate streams by purpose, tick and world, independent of hash salt."""
    key = "|".join(map(str, (seed,) + parts))
    return random.Random(int.from_bytes(hashlib.blake2s(key.encode()).digest(), "big"))


class Move(NamedTuple):
    actor: str
    state: int
    action: int


class Dynamics:
    def init(self, world, rng):
        pass

    def move(self, world, move, rng):
        """Return a raw successor index given the pre-action world."""
        if world["rules"]:
            return world["rules"][move.state][move.action]
        x, a = move.state, move.action
        n = world["size"]
        d = 1 + world["law"] % (n - 1)
        return (x + d, x - d, -x)[a] % n

    def settle(self, world, moves, rng, emit):
        """Apply changes to shared state only after collecting all moves."""

    def edges(self, world):
        if world["rules"]:
            return [[i, j] for i, row in enumerate(world["rules"]) for j in row]
        return [[i, self.move(world, Move("", i, a), None)]
                for i in range(world["size"]) for a in range(3)]


class Graph(Dynamics):
    def init(self, w, rng):
        n = w["size"]
        # A connected cycle plus a directed shortcut at each node.
        if not w["rules"]:
            w["rules"] = [[(i+1) % n, (i-1) % n, rng.randrange(n)] for i in range(n)]

    def move(self, w, m, rng):
        return w["rules"][m.state][(m.action + w["law"]) % 3]


class Constructive(Graph):
    def settle(self, w, moves, rng, emit):
        if not w["mutable"]:
            return
        # Ordered resolution. Two requests at one node compose.
        for m in moves:
            if m.action == 2:
                row = w["rules"][m.state]
                before = row[2]
                row[2] = w["rules"][before][0]
                emit("construct", actor=m.actor, node=m.state, before=before, target=row[2])


class Cellular(Dynamics):
    def init(self, w, rng):
        w["values"] = w["initial"] or [rng.randrange(2) for _ in range(w["size"])]
        w["rows"] = [w["values"][:]]

    def move(self, w, m, rng):
        # Entities address cells. A binary local sensor is packed into
        # the successor address, creating an aliased finite observation.
        return (m.state + m.action - 1 + w["values"][m.state]) % w["size"]

    def settle(self, w, moves, rng, emit):
        row = w["values"][:]
        n = len(row)
        for m in moves:
            if m.action == 1:
                row[m.state] ^= 1

        def read(i):
            if w["boundary"] == "fixed" and (i < 0 or i >= n):
                return 0
            return row[i % n]
        w["values"] = [(w["law"] >> (4*read(i-1) + 2*read(i) + read(i+1))) & 1
                       for i in range(n)]
        w["rows"] = (w["rows"] + [w["values"][:]])[-16:]

    def edges(self, w):
        n = w["size"]
        return [[i, (i+1) % n] for i in range(n - int(w["boundary"] == "fixed"))]


class Logical(Dynamics):
    """Facts are bits, with one seeded Horn implication per fact."""
    def move(self, w, m, rng):
        x, a = m.state, m.action
        width = w["size"].bit_length() - 1
        k = w["law"] % width
        if a == 0:
            return x | (1 << k)
        if a == 1:
            return x | ((x << 1) & ((1 << width) - 1)) | ((x >> (width-1)) & 1)
        return x & ~(1 << k)


class Register(Dynamics):
    def move(self, w, m, rng):
        x, a = m.state, m.action
        return ((x << 1) | (w["law"] & 1), x >> 1, x ^ w["law"])[a] % w["size"]


class Combinatorial(Dynamics):
    """Permute positions in a bit word, preserving Hamming weight."""
    def move(self, w, m, rng):
        x = m.state
        width = (w["size"] - 1).bit_length()
        i = w["law"] % width
        j = (i + 1 + m.action) % width
        swap = ((x >> i) ^ (x >> j)) & 1
        y = x ^ ((swap << i) | (swap << j))
        return y if y < w["size"] else x


class Causal(Dynamics):
    """Binary structural equations with a chain and single-node do operations."""
    def move(self, w, m, rng):
        width = w["size"].bit_length() - 1
        x = m.state
        i = m.action % width
        x ^= 1 << i
        for j in range(i + 1, width):
            y = ((x >> (j-1)) ^ (w["law"] >> j)) & 1
            x = (x & ~(1 << j)) | (y << j)
        return x


class Resource(Dynamics):
    def move(self, w, m, rng):
        x = m.state
        return (min(w["size"]-1, x + int(w["stock"] > w["law"])),
                max(0, x-1), x//2)[m.action]

    def settle(self, w, moves, rng, emit):
        for m in moves:
            if m.action == 1 and m.state and w["stock"] < 4096:
                w["stock"] += 1
                emit("deposit", actor=m.actor, value=1)


class Information(Dynamics):
    def move(self, w, m, rng):
        if m.action == 2:
            return rng.randrange(w["size"])
        return (m.state + (1 if m.action else -1) * w["law"]) % w["size"]

    def edges(self, w):
        return [[i, self.move(w, Move("", i, a), None)]
                for i in range(w["size"]) for a in range(2)]


DYNAMICS = dict(algebraic=Dynamics(), relational=Graph(), cellular=Cellular(),
                logical=Logical(), computational=Register(), causal=Causal(),
                combinatorial=Combinatorial(), resource=Resource(),
                information=Information(), constructive=Constructive())


def materialize(spec, seed):
    import copy
    world = copy.deepcopy(spec)
    n = world["size"]
    world.update(values=[0]*n, rows=[])
    DYNAMICS[world["kind"]].init(world, stream(seed, "world", world["id"]))
    return world


def describe(world, residents):
    public = {k: world[k] for k in ("id", "kind", "size", "law", "stock", "rows",
                                     "noise", "learning", "recharge", "mutable", "drift")}
    n = world["size"]
    counts = [0]*n
    for agent in residents:
        counts[world["labels"].index(agent["obs"])] += 1
    public["values"] = world["values"] if world["kind"] == "cellular" else counts
    public["edges"] = DYNAMICS[world["kind"]].edges(world)
    return public
