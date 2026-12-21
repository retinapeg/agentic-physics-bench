"""Session-side instrument. This file sees the public brief only."""

import datetime
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOG = HERE / "events.jsonl"
SECTIONS = ("model", "prediction", "check")


def append(kind, body):
    record = {
        "event": kind,
        "value": body,
        "utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    with LOG.open("a", encoding="utf-8") as out:
        out.write(json.dumps(record, ensure_ascii=False) + "\n")


def main(args):
    history = (
        [json.loads(x)["event"] for x in LOG.read_text().splitlines()]
        if LOG.exists()
        else []
    )
    order = ("start", *SECTIONS, "submit")
    if len(history) >= len(order) or history != list(order[: len(history)]):
        sys.exit("Closed or inconsistent session.")
    expected = order[len(history)]
    if not args or args[0] != expected:
        sys.exit("Next command: " + expected)
    if expected == "start":
        append("start", None)
        print((HERE / "brief.txt").read_text())
    elif expected == "submit":
        if len(args) != 4:
            sys.exit("submit EXPONENT RATIO DETUNING_OR_NA")
        append("submit", args[1:])
        print("Recorded. No scoring feedback.")
    else:
        body = " ".join(args[1:]).strip()
        if not 1 <= len(body) <= 1500:
            sys.exit("Use 1–1500 characters per field.")
        append(expected, body)
        print("Recorded. Next: " + order[len(history) + 1])


if __name__ == "__main__":
    main(sys.argv[1:])
