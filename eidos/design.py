"""Pure transformations of initial conditions. No live engine is mutated."""
import copy
from .config import validate, require, keys, sequence
from .worlds import materialize


def derive(config, changes):
    """Build a new validated specification using at most 32 named operations.

    Cloning freezes generated graph rows or initial cells. Merging only pools
    residents of isolated worlds with identical laws and starting conditions.
    """
    sequence(changes, "edits", 32)
    result = validate(config)
    for edit in changes:
        require(type(edit) is dict and type(edit.get("op")) is str, "Expected an edit")
        op = edit["op"]
        schema = {"clone": ("world", "as"), "modify": ("world", "set"),
                  "isolate": ("world",), "remove": ("world",), "connect": ("channel",),
                  "merge": ("world", "into")}
        require(op in schema, "Unknown edit")
        fields = ("op",) + schema[op]
        keys(edit, fields, fields)
        by_id = {w["id"]: w for w in result["worlds"]}
        if op == "connect":
            result["channels"].append(copy.deepcopy(edit["channel"]))
        else:
            wid = edit["world"]
            require(type(wid) is str and wid in by_id, "Unknown edit target")
            w = by_id[wid]
            if op == "clone":
                realized = materialize(w, result["seed"])
                if w["kind"] in ("relational", "constructive"):
                    w["rules"] = realized["rules"]
                if w["kind"] == "cellular":
                    w["initial"] = realized["values"]
                result["worlds"].append(dict(copy.deepcopy(w), id=edit["as"]))
            elif op == "modify":
                changeset = edit["set"]
                require(type(changeset) is dict and "id" not in changeset, "IDs are immutable")
                if "size" in changeset:
                    w.pop("labels", None)
                w.update(copy.deepcopy(changeset))
            elif op == "merge":
                target = edit["into"]
                require(type(target) is str and target in by_id and target != wid, "Invalid merge target")
                pair = {target, wid}
                require(all(c["source"] not in pair and c["target"] not in pair
                            for c in result["channels"]), "Isolate both worlds before a merge")
                def basis(s):
                    state = materialize(s, result["seed"])
                    return {k: v for k, v in state.items() if k not in ("id", "entities")}
                require(basis(w) == basis(by_id[target]), "Merge requires identical initial substrates")
                by_id[target]["entities"].extend(w["entities"])
                result["worlds"].remove(w)
            else:
                result["channels"] = [c for c in result["channels"] if wid not in (c["source"], c["target"])]
                if op == "remove":
                    result["worlds"].remove(w)
        result = validate(result)
    return result
