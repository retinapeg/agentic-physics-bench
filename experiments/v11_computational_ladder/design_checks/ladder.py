"""Use the measured Step 1 ranges and tolerances for development examples only."""
import json
from functools import lru_cache

from . import trial
from .common import HERE


@lru_cache(maxsize=1)
def _steps():
    data = json.loads((HERE/"tables"/"ladder.json").read_bytes())
    return {(step["family"], step["step"]): step for step in data["steps"]}


def generate(family, step, split, seed):
    """Select the first acceptable draw and return the public record and private key."""
    spec = _steps()[family, step]
    public, key = trial.generate(family, step, split, seed, tolerance=spec["tolerance"],
                                 narrow=spec["narrow"])
    key.update(tolerance=spec["tolerance"], scale=spec["scale"], narrowed=spec["narrow"])
    return public, key
