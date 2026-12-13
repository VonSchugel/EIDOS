"""Seeded, bounded protocols. One call produces one independent experimental unit."""
import json
from math import isfinite

from .study_learning import adaptation, depth, discovery, transfer
from .study_population import influence, selection
from .study_social import coevolution, communication, construction, organization
from .study_alignment import alignment
from .study_composition import composition
from .study_inheritance import inheritance


PROTOCOLS = {
    "EXP-001": ("Structural Discovery", discovery),
    "EXP-002": ("Latent Computational Depth", depth),
    "EXP-003": ("Evolution of Predictive Competence", selection),
    "EXP-004": ("Emergent Communication", communication),
    "EXP-005": ("Cross-Universe Transfer", transfer),
    "EXP-006": ("Inter-Universe Influence", influence),
    "EXP-007": ("Coevolution", coevolution),
    "EXP-008": ("Emergent Organization", organization),
    "EXP-009": ("Environmental Adaptation", adaptation),
    "EXP-010": ("Constructive Intelligence", construction),
    "EXP-011": ("Learned Graph Alignment", alignment),
    "EXP-012": ("Compositional Depth", composition),
    "EXP-013": ("Inheritance and Adaptation", inheritance),
}
STAGE_TWO = ("EXP-011", "EXP-012", "EXP-013")
TITLES = {code: item[0] for code, item in PROTOCOLS.items()}


def run(code, seed):
    """Return a JSON-compatible result. Each effect contrasts paired arms within seed."""
    if not isinstance(code, str) or code not in PROTOCOLS:
        raise ValueError("Unknown experiment code")
    if type(seed) is not int or seed < 0 or seed > 2**31 - 1:
        raise ValueError("Expected a 31-bit nonnegative integer seed")
    title, protocol = PROTOCOLS[code]
    result = protocol(seed)
    metrics = result["metrics"]
    if "effect" not in metrics or not all(
        type(v) in (int, float) and isfinite(v) for v in metrics.values()
    ):
        raise ValueError("Invalid protocol output")
    record = dict(result, code=code, seed=seed, title=title, version="1.0")
    # Canonical JSON containers also for results consumed prior to persistence.
    return json.loads(json.dumps(record, allow_nan=False))
