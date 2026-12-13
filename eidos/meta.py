"""Directed capabilities for crossing finite worlds.

Channels execute in declared order at the barrier before local decisions.
Only this module receives multiple worlds' records during an engine step.
"""
from . import entities
from .worlds import stream


def information(c, src, dst, donors, recipients, seed, tick):
    symbol = donors[0]["obs"]
    value = c["map"][symbol] if "map" in c else symbol % dst["size"]
    if value is not None:
        for agent in recipients:
            agent["signal"] = value
    return dict(value=value, sent=symbol, applied=value is not None,
                actor=donors[0]["id"], recipients=[a["id"] for a in recipients])


def resource(c, src, dst, donors, recipients, seed, tick):
    amount = int(src["stock"] > 0 and dst["stock"] < 4096)
    src["stock"] -= amount
    dst["stock"] += amount
    return dict(value=amount, applied=bool(amount))


def migration(c, src, dst, donors, recipients, seed, tick):
    if len(donors) < 2 or len(recipients) >= 32:
        return dict(value=0, applied=False, reason="population bound")
    a = donors[-1]
    a.update(world=dst["id"], signal=None)
    result = dict(actor=a["id"], value=1, applied=True)
    if "alignment" in a["brain"]:
        result["cleared_hints"] = len(a["brain"].pop("alignment"))
    return result


def structural(c, src, dst, donors, recipients, seed, tick):
    node = donors[0]["obs"]
    before = dst["rules"][node]
    dst["rules"][node] = src["rules"][node][:]
    return dict(value=node, before=before, after=dst["rules"][node][:], applied=True)


def educational(c, src, dst, donors, recipients, seed, tick):
    for a in donors:
        for b in recipients:
            if entities.teach(a["brain"], b["brain"]):
                return dict(actor=a["id"], recipient=b["id"], value=1, applied=True)
    return dict(value=0, applied=False, reason="no compatible model")


def evolutionary(c, src, dst, donors, recipients, seed, tick):
    a, b = donors[0], recipients[-1]
    old = b["id"]
    result = entities.clone_genome(a["brain"], stream(seed, "inherit", tick,
                                   src["id"], dst["id"]).randrange(2**31))
    b.update(brain=result, age=0, correct=0, counts=[0]*3, generation=a["generation"]+1,
             parent=a["id"], action=0, prediction=0, signal=None,
             id=f"{dst['id']}:in:{tick}:{src['id']}")
    return dict(actor=a["id"], recipient=b["id"], replaced=old, value=1, applied=True)


def alignment(c, src, dst, donors, recipients, seed, tick):
    """Align observed symbols using two support operations, then transfer the third."""
    from .alignment import transfer
    sender = next((a for a in donors if a["brain"]["kind"] == "table"), None)
    receiver = next((a for a in recipients if a["brain"]["kind"] == "table"), None)
    removed = sum(len(a["brain"].pop("alignment", {})) for a in recipients
                  if sender is None or a is not receiver)
    if sender is None or receiver is None:
        return dict(value=0, applied=False, removed=removed, reason="table controller required at both ends")
    result = transfer(sender["brain"], receiver["brain"])
    result["removed"] += removed
    return dict(result, actor=sender["id"], recipient=receiver["id"])


def causal(c, src, dst, donors, recipients, seed, tick):
    old = dst["law"]
    dst["law"] = (old + donors[0]["obs"]) % 256
    return dict(actor=donors[0]["id"], before=old, value=dst["law"], applied=True)


def hierarchical(c, src, dst, donors, recipients, seed, tick):
    # A child's clock can only run on admitted parent pulses.
    return dict(value=int(donors[0]["obs"] % 2 == 0), applied=True, actor=donors[0]["id"])


HANDLERS = {f.__name__: f for f in (information, resource, migration, structural,
                                     educational, evolutionary, causal, hierarchical, alignment)}


class MetaEnvironment:
    def __init__(self, channels):
        self.channels = channels

    def deliver(self, engine):
        parents = {}
        for c in self.channels:
            kind, s, t = c["kind"], c["source"], c["target"]
            if kind == "hierarchical":
                parents[t] = (s, False)
            if engine.tick % c["period"]:
                continue
            result = HANDLERS[kind](c, engine.worlds[s], engine.worlds[t],
                                    engine.residents(s), engine.residents(t),
                                    engine.config["seed"], engine.tick)
            engine.emit(kind, t, source=s, target=t, **result)
            if kind == "hierarchical":
                parents[t] = (s, bool(result["value"]))

        def enabled(wid):
            if engine.tick % engine.worlds[wid]["period"]:
                return False
            if wid not in parents:
                return True
            parent, gate = parents[wid]
            return gate and enabled(parent)

        return {w for w in engine.worlds if enabled(w)}
