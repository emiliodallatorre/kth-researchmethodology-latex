"""Export an offline browser replay from a recorded batch trial."""

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from importlib.resources import files
from itertools import islice
from pathlib import Path
from typing import Any
from zipfile import BadZipFile

import numpy as np

DISPLAY_EVENTS = {"assignment", "claim", "outbid", "orphaned", "completion", "failure", "detection",
                  "observation_summary"}


@dataclass(frozen=True)
class Replay:
    trial: int
    metadata: dict[str, str]
    steps: list[int]
    times: list[float]
    positions: list[list[list[float] | None]]
    targets: list[list[float]]
    events: list[dict[str, Any]]


def _recording_path(batch: Path, name: str) -> Path:
    path = (batch / name).resolve()
    if not path.is_relative_to(batch):
        raise ValueError(f"recording is outside the batch directory: {name}")
    return path


def _load_events(path: Path, last_step: int) -> list[dict[str, Any]]:
    events = []
    previous_step = -1
    last_kind = None
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            event = json.loads(line)
            step, kind = (event.get("step"), event.get("kind")) if isinstance(event, dict) else (None, None)
            if (type(step) is not int or not previous_step <= step <= last_step
                    or not isinstance(kind, str)
                    or (line_number == 1 and (kind != "trial_start" or step != 0))):
                raise ValueError(f"invalid event at {path}:{line_number}")
            if kind in DISPLAY_EVENTS:
                events.append(event)
            previous_step, last_kind = step, kind
    if last_kind != "trial_end" or previous_step != last_step:
        raise ValueError(f"event log and trajectory do not end at the same step: {path}")
    return events


def load_replay(batch: Path, trial: int) -> Replay:
    if trial < 1:
        raise ValueError("trial must be a positive, one-based row number")
    batch = batch.resolve()
    with (batch / "trials.csv").open(newline="", encoding="utf-8") as stream:
        row = next(islice(csv.DictReader(stream), trial - 1, trial), None)
    if row is None:
        raise ValueError(f"trial {trial} is not in {batch / 'trials.csv'}")
    if not row.get("trajectory_file") or not row.get("event_file"):
        raise ValueError(f"trial {trial} has no recordings; run the batch with --record")

    path = _recording_path(batch, row["trajectory_file"])
    with np.load(path, allow_pickle=False) as data:
        steps, times, positions, targets = (data[key] for key in ("steps", "time", "positions", "targets"))
    if (steps.ndim != 1 or not steps.size or steps.dtype.kind not in "iu"
            or steps[0] != 0 or np.any(steps[1:] <= steps[:-1])
            or int(steps[-1]) != int(row["steps"])
            or times.shape != steps.shape or not np.isfinite(times).all()
            or times[0] != 0 or np.any(times[1:] <= times[:-1])
            or positions.shape != (len(steps), int(row["N"]), 2)
            or targets.shape != (int(row["total_targets"]), 2) or not np.isfinite(targets).all()):
        raise ValueError(f"invalid trajectory for trial {trial}: {path}")
    present = np.isfinite(positions).all(axis=2)
    if not (present | np.isnan(positions).all(axis=2)).all():
        raise ValueError(f"invalid drone position in {path}")
    frames = [[point.tolist() if visible else None for point, visible in zip(frame, mask)]
              for frame, mask in zip(positions, present)]
    events = _load_events(_recording_path(batch, row["event_file"]), int(steps[-1]))
    metadata = {key: row[key] for key in ("seed", "strategy", "failure_condition", "R_c")}
    # Present only in batches that use a limited station or multiple failures.
    for key in ("station_range", "failure_fraction"):
        if row.get(key):
            metadata[key] = row[key]
    return Replay(trial, metadata, steps.tolist(), times.tolist(), frames, targets.tolist(), events)


def write_replay(replay: Replay, output: Path) -> None:
    template = files("drone_swarm_sim.visualization").joinpath("replay.html").read_text(encoding="utf-8")
    # Keep data inside the inert JSON script element even if a CSV field contains markup.
    payload = json.dumps(asdict(replay), allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    with output.open("x", encoding="utf-8") as stream:
        stream.write(template.replace("__REPLAY_DATA__", payload))


def main() -> None:
    parser = argparse.ArgumentParser(description="Export a recorded trial as an interactive HTML replay")
    parser.add_argument("--batch", required=True, type=Path, help="directory containing trials.csv")
    parser.add_argument("--trial", type=int, default=1, help="one-based data row in trials.csv (default: 1)")
    parser.add_argument("--output", type=Path, help="new HTML file (default: <batch>/replay-<trial>.html)")
    args = parser.parse_args()
    output = args.output or args.batch / f"replay-{args.trial}.html"
    try:
        write_replay(load_replay(args.batch, args.trial), output)
    except (OSError, ValueError, KeyError, BadZipFile) as error:
        parser.exit(1, f"Could not export replay: {error}\n")
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
