"""One fresh required-tool development episode using the frozen V2 runner."""
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
import run_v2


def _code_without_module_docstring(source):
    # The project made editorial changes to module docstrings after the V2 freeze.
    tree = ast.parse(source)
    if ast.get_docstring(tree, clean=False) is not None:
        del tree.body[0]
    return ast.dump(tree)


def preflight():
    """Verify the V2 release inputs and the local CLI without contacting a model."""
    manifest_path = run_v2.MANIFEST
    try:
        frozen_manifest = subprocess.check_output(
            ["git", "show", "v2.0.0:data/v2/freeze_manifest.json"],
            cwd=ROOT, stderr=subprocess.DEVNULL,
        )
    except subprocess.CalledProcessError as exc:
        raise ValueError("V2 release tag v2.0.0 is required; use a clone with release tags.") from exc
    if manifest_path.read_bytes() != frozen_manifest:
        raise ValueError("The V2 freeze manifest differs from the release tag.")
    manifest = json.loads(frozen_manifest)
    for rel, digest in manifest["sha256"].items():
        current = (ROOT / rel).read_bytes()
        if hashlib.sha256(current).hexdigest() == digest:
            continue
        if rel.endswith(".py"):
            original = subprocess.check_output(["git", "show", f"v2.0.0:{rel}"], cwd=ROOT)
            if (hashlib.sha256(original).hexdigest() == digest
                    and _code_without_module_docstring(current) == _code_without_module_docstring(original)):
                continue
        raise ValueError(f"{rel} differs from the V2 freeze.")

    settings = {
        "claude_argv": run_v2.models.CLAUDE_ARGV,
        "model": run_v2.models.CLAUDE_MODEL,
        "effort": run_v2.models.EFFORT,
        "timeout_s": run_v2.TIMEOUT_S,
        "env_controls": run_v2.ENV_CONTROLS,
        "tolerance_m_per_s2": run_v2.evaluate.TOLERANCE,
        "accepted_units": list(run_v2.evaluate.ACCEPTED_UNITS),
    }
    for name, value in settings.items():
        if manifest[name] != value:
            raise ValueError(f"{name} differs from the V2 freeze.")
    expected = manifest["claude_code_version"]
    try:
        probe = subprocess.run(
            ["claude", "--version"], capture_output=True, text=True, check=True, timeout=10,
        )
    except (FileNotFoundError, subprocess.SubprocessError) as exc:
        raise ValueError(f"Live mode requires Claude Code {expected} on PATH.") from exc
    observed = probe.stdout.split()
    if not observed or observed[0] != expected:
        version = observed[0] if observed else "unknown"
        raise ValueError(f"Live mode requires Claude Code {expected}; found {version}.")
    return manifest


def run_live(config: dict, output: Path) -> dict:
    """Run one opted-in episode. The calling CLI owns opt-in and the private output directory."""
    manifest = preflight()
    task_id, rep = config["task_id"], config["rep"]
    plan = json.loads((run_v2.DATA / "dev_plan.json").read_bytes())
    if not any((row["task_id"], row["condition"], row["rep"]) == (task_id, "required_tool", rep)
               for row in plan):
        raise ValueError("The requested required-tool episode is absent from the frozen development plan.")

    directory = output / "live"
    directory.mkdir(mode=0o700)
    raw = directory / "raw"
    raw.mkdir(mode=0o700)
    provider = run_v2.models.call_claude
    turns = iter((1, 2))

    def record_and_call(prompt):
        # The native episode record redacts paths. Preserve exact input alongside the raw output.
        turn = next(turns)
        (raw / f"turn-{turn}-prompt.txt").write_bytes(prompt.encode("utf-8"))
        return provider(prompt)

    # Scope the legacy runner's module-level destinations and settings to this invocation.
    with (
        patch.multiple(run_v2, RAW_DIR=raw, EPISODES={"dev": directory / "episodes.jsonl"},
                       ATTEMPTS={"dev": directory / "attempts.jsonl"}),
        patch.multiple(run_v2.models, TIMEOUT_S=run_v2.TIMEOUT_S, call_claude=record_and_call),
        patch.dict(os.environ, run_v2.ENV_CONTROLS),
    ):
        return run_v2.run_episode("dev", task_id, "required_tool", rep, "independent-v2-development",
                                  manifest["claude_code_version"])
