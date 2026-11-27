"""Re-run the V2 physics workflow with replies from published development episodes."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import agent_v2
import evaluate
import run_v2


def require_match(label, actual, expected):
    if actual != expected:
        raise ValueError(f"{label} differs from the recorded V2 evidence")


def replay_episode(case, key, original):
    condition = original["condition"]
    episode_id = original["episode_id"]
    turns = original["turns"]
    require_match(f"{episode_id} validity", original["valid"], True)
    require_match(f"{episode_id} control violations", original["control_violations"], None)
    require_match(f"{episode_id} turn sequence", [t["turn"] for t in turns], [1, 2])
    hashes, first_prompt, second_template = run_v2.render_prompts(case, condition)
    require_match(f"{episode_id} prompt templates", hashes, original["prompt_template_sha256"])
    replayed_turns = []

    def recorded_reply(prompt, turn):
        require_match(f"{episode_id} replay order", turn, len(replayed_turns) + 1)
        recorded = turns[turn - 1]
        label = f"{episode_id} turn {turn}"
        require_match(f"{label} prompt", prompt, recorded["prompt"])
        digest = run_v2.sha256(prompt)
        require_match(f"{label} prompt hash", digest, recorded["prompt_sha256"])
        require_match(f"{label} control violations", recorded["control_violations"], [])
        reply = recorded["response_text"]
        if not isinstance(reply, str) or not reply.strip():
            raise ValueError(f"{label} is missing the recorded reply")
        require_match(f"{label} public reply", reply, recorded["cli"]["result_text"])
        replayed_turns.append({"turn": turn, "prompt": prompt, "prompt_sha256": digest, "response_text": reply})
        return reply

    state = agent_v2.run_episode_v2(case, condition, first_prompt, second_template, recorded_reply)
    reference = key["a_ref"]
    turn1 = state["turn1"].copy()
    turn1["grade"] = evaluate.grade(turn1["answer"], None, reference) if turn1["kind"] == "final" else None
    grade = evaluate.grade(state["answer"], state["error"], reference)
    checks = {
        "tool": state["tool"],
        "tool_executions": state["tool_executions"],
        "tool_section": state["tool_section"],
        "turn_kinds": state["turn_kinds"],
        "required_compliant": state["required_compliant"],
        "turn1": turn1,
        "parsed": state["answer"],
        "error": state["error"],
        "grade": grade,
        "a_ref": reference,
        "accepted_units": list(evaluate.ACCEPTED_UNITS),
        "tolerance": evaluate.TOLERANCE,
    }
    for field, value in checks.items():
        require_match(f"{episode_id} {field}", value, original[field])
    require_match(f"{episode_id} replies processed", len(replayed_turns), len(turns))
    require_match(f"{episode_id} historical model calls", len(replayed_turns), original["model_calls"])
    return {
        "episode_id": episode_id, "split": original["split"], "task_id": case["id"],
        "rep": original["rep"], "condition": condition, "turns": replayed_turns, **checks,
    }


def run_replay(config: dict) -> list[dict]:
    """Verify the source fixture and replay each declared policy exactly once, offline."""
    if config.get("split") != "dev":
        raise ValueError("the replay requires the V2 development split")
    conditions = config.get("conditions")
    if (not isinstance(conditions, list) or len(conditions) != len(agent_v2.CONDITIONS)
            or any(name not in conditions for name in agent_v2.CONDITIONS)):
        raise ValueError("the replay requires all three V2 conditions once each")
    task_id = config.get("task_id")
    rep = config.get("rep")
    if not isinstance(task_id, str) or type(rep) is not int or rep < 1:
        raise ValueError("expected a development task ID and a positive integer repetition")

    data = run_v2.EPISODES["dev"].read_bytes()
    require_match("development episode file SHA-256", hashlib.sha256(data).hexdigest(), config.get("source_sha256"))
    matches = {}
    try:
        for line in data.splitlines():
            row = json.loads(line)
            if (row["split"], row["task_id"], row["rep"]) == ("dev", task_id, rep):
                condition = row["condition"]
                if condition in matches:
                    raise ValueError(f"duplicate {condition} episode for {task_id}, rep {rep}")
                matches[condition] = row
        if set(matches) != set(conditions):
            raise ValueError(f"incomplete or unexpected conditions for {task_id}, rep {rep}")
        case, key = run_v2.load_task("dev", task_id)
        return [replay_episode(case, key, matches[c]) for c in conditions]
    except (KeyError, IndexError, TypeError) as exc:
        raise ValueError(f"malformed V2 development evidence for {task_id}, rep {rep}: {exc}") from exc
