"""Replay the published V2 development case, or opt in to one fresh episode."""
import argparse
import hashlib
import json
import platform
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / ".reproduction" / "runs"
PIN = (HERE / ".python-version").read_text().strip()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False, sort_keys=True)
        stream.write("\n")


def provenance(mode, config):
    frozen = json.loads((ROOT / "data/v2/freeze_manifest.json").read_bytes())
    inputs = [
        *frozen["sha256"], "data/v2/freeze_manifest.json", "results/v2/episodes_dev.jsonl",
        "src/agent.py", "reproduction/v2/case.json", "reproduction/v2/reproduce.py",
        "reproduction/v2/replay.py", "reproduction/v2/live.py", "reproduction/v2/.python-version",
    ]
    git_head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    dirty = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=all", "--", *inputs], cwd=ROOT, text=True
    ).splitlines()
    settings = ("model", "claude_code_version", "claude_argv", "env_controls", "effort", "timeout_s",
                "tolerance_m_per_s2", "accepted_units")
    return {
        "mode": mode, "started_utc": datetime.now(timezone.utc).isoformat(), "config": config,
        "git_commit": git_head, "changed_input_files": dirty,
        "python": platform.python_version(), "implementation": platform.python_implementation(),
        "platform": platform.platform(), "input_sha256": {name: digest(ROOT / name) for name in inputs},
        "v2_settings": {name: frozen[name] for name in settings},
        "sampling": {"temperature": "CLI default", "top_p": "CLI default", "model_seed": "unavailable"},
        "max_new_provider_calls": 0 if mode == "smoke" else 2,
        "conditions": config["conditions"] if mode == "smoke" else ["required_tool"],
        "retries": 0, "max_tool_executions_per_episode": 1,
    }


def execute(mode, output, config):
    write_json(output / "manifest.json", provenance(mode, config))
    if mode == "smoke":
        from replay import run_replay
        records = run_replay(config)
        with (output / "episodes.jsonl").open("x", encoding="utf-8") as stream:
            for record in records:
                stream.write(json.dumps(record, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n")
        calls = 0
        usable = True
    else:
        from live import run_live
        episode = run_live(config, output)
        records = [episode]
        calls = episode["model_calls"]
        usable = (episode["valid"] and len(episode["turns"]) == 2
                  and all(t["returncode"] == 0 and not t["timed_out"] for t in episode["turns"])
                  and episode["grade"]["outcome"] != "missing_output")

    result = {
        "mode": mode, "status": "completed" if usable else "invalid_or_incomplete",
        "task_id": config["task_id"], "episodes": len(records),
        "replayed_turns": sum(len(r["turns"]) for r in records) if mode == "smoke" else 0,
        "new_provider_calls": calls, "correct": sum(r["grade"]["correct"] is True for r in records),
        "conditions": [{"condition": r["condition"], "grade": r["grade"],
                        "tool_executions": r["tool_executions"]} for r in records],
    }
    write_json(output / "summary.json", result)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    commands.add_parser("smoke", help="offline replay of three recorded episodes")
    live = commands.add_parser("live", help="one new required-tool episode on the same development task")
    live.add_argument("--allow-model-calls", required=True, action="store_true",
                      help="authorize up to two Claude CLI calls with the frozen settings")
    args = parser.parse_args(argv)
    if platform.python_implementation() != "CPython" or platform.python_version() != PIN:
        parser.exit(2, f"Use CPython {PIN} as described in REPRODUCE.md. Found {platform.python_version()}.\n")
    RUNS.mkdir(parents=True, exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix=args.mode + "-", dir=RUNS))
    print(f"Run directory: {output}", flush=True)
    try:
        config = json.loads((HERE / "case.json").read_bytes())
        result = execute(args.mode, output, config)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        write_json(output / "failure.json", {"mode": args.mode, "error": str(exc)})
        print(str(exc), file=sys.stderr)
        return 1
    print(f"{result['status']}: {result['correct']}/{result['episodes']} correct, "
          f"{result['replayed_turns']} replayed turns, {result['new_provider_calls']} new provider calls")
    return 0 if result["status"] == "completed" else 1


if __name__ == "__main__":
    sys.exit(main())
