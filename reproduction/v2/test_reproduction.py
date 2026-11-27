"""Regression checks for the independent V2 entry point. All provider replies are offline."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import live
import replay
import reproduce

ROOT = reproduce.ROOT
sys.path.insert(0, str(ROOT))
from tests.test_v2_run import fake_call

CONFIG = json.loads((reproduce.HERE / "case.json").read_bytes())


class ReproductionTests(unittest.TestCase):
    def test_smoke_is_repeatable_and_offline(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(reproduce, "RUNS", Path(tmp)), \
                patch.object(live.run_v2.models, "call_claude", side_effect=AssertionError("provider called")), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual([reproduce.main(["smoke"]) for _ in range(2)], [0, 0])
            a, b = sorted(Path(tmp).iterdir())
            for name in ("episodes.jsonl", "summary.json"):
                self.assertEqual((a / name).read_bytes(), (b / name).read_bytes())
            result = json.loads((a / "summary.json").read_bytes())
            self.assertEqual((result["correct"], result["replayed_turns"], result["new_provider_calls"]), (3, 6, 0))
            self.assertEqual([r["tool_executions"] for r in result["conditions"]], [0, 1, 1])
            manifest = json.loads((a / "manifest.json").read_bytes())
            self.assertEqual(manifest["python"], reproduce.PIN)
            self.assertEqual(manifest["input_sha256"]["results/v2/episodes_dev.jsonl"], CONFIG["source_sha256"])

    def test_changed_recorded_prompt_fails_even_if_source_hash_is_updated(self):
        episodes = [json.loads(line) for line in live.run_v2.EPISODES["dev"].read_bytes().splitlines()]
        target = next(r for r in episodes if r["task_id"] == CONFIG["task_id"] and r["rep"] == CONFIG["rep"])
        target["turns"][1]["prompt"] += " altered"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "episodes.jsonl"
            path.write_text("\n".join(json.dumps(r) for r in episodes))
            with patch.dict(live.run_v2.EPISODES, dev=path):
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    replay.run_replay(CONFIG)
                with self.assertRaisesRegex(ValueError, "turn 2 prompt"):
                    replay.run_replay(dict(CONFIG, source_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))

    def test_live_requires_explicit_opt_in(self):
        with patch.object(live, "run_live") as provider, contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as stopped:
                reproduce.main(["live"])
            self.assertEqual(stopped.exception.code, 2)
            provider.assert_not_called()

    def test_wrong_cli_stops_before_any_model_call(self):
        real_run = subprocess.run

        def version_stub(command, *args, **kwargs):
            if command == ["claude", "--version"]:
                return subprocess.CompletedProcess(command, 0, stdout="0.0.0 (test)")
            return real_run(command, *args, **kwargs)

        with tempfile.TemporaryDirectory() as tmp, patch.object(subprocess, "run", side_effect=version_stub), \
                patch.object(live.run_v2.models, "call_claude") as provider:
            with self.assertRaisesRegex(ValueError, "requires Claude Code 2.1.280"):
                live.run_live(CONFIG, Path(tmp))
            self.assertEqual(list(Path(tmp).iterdir()), [])
            provider.assert_not_called()

    def test_live_uses_fresh_private_destinations_and_retains_invalid_evidence(self):
        frozen = json.loads(live.run_v2.MANIFEST.read_bytes())
        replies = [t["response_text"] for t in replay.run_replay(CONFIG)[-1]["turns"]]
        originals = {p: reproduce.digest(p) for p in (live.run_v2.ATTEMPTS["dev"], live.run_v2.EPISODES["dev"])}
        for invalid in (False, True):
            with self.subTest(invalid=invalid), tempfile.TemporaryDirectory() as tmp, \
                    patch.object(live, "preflight", return_value=frozen), \
                    patch.object(live.run_v2.models, "call_claude",
                                 side_effect=[fake_call(r, extra_model=invalid) for r in replies]) as provider:
                target = Path(tmp)
                before = os.environ.get("CLAUDE_CODE_DISABLE_ADVISOR_TOOL")
                summary = reproduce.execute("live", target, CONFIG)
                self.assertEqual(os.environ.get("CLAUDE_CODE_DISABLE_ADVISOR_TOOL"), before)
                self.assertEqual(summary["status"], "invalid_or_incomplete" if invalid else "completed")
                self.assertEqual(summary["new_provider_calls"], 1 if invalid else 2)
                self.assertEqual(summary["correct"], 0 if invalid else 1)
                folder = target / "live"
                self.assertEqual((folder.stat().st_mode & 0o777), 0o700)
                record = json.loads((folder / "episodes.jsonl").read_bytes())
                self.assertEqual(len(record["turns"]), provider.call_count)
                self.assertEqual(json.loads((folder / "attempts.jsonl").read_bytes())["reserved_calls"], 2)
                for turn in record["turns"]:
                    raw = folder / "raw"
                    self.assertTrue((raw / Path(turn["raw_trace"]).name).is_file())
                    self.assertEqual((raw / f"turn-{turn['turn']}-prompt.txt").read_text(), turn["prompt"])
                with self.assertRaises(FileExistsError):
                    live.run_live(CONFIG, target)
                self.assertEqual(provider.call_count, 1 if invalid else 2)
        self.assertEqual({p: reproduce.digest(p) for p in originals}, originals)
