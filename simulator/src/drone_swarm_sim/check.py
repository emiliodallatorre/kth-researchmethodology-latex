"""Run the full local check: test suite, then an end-to-end smoke run of the real tools.

Usage, from ``simulator/``::

    uv run check              # tests and the end-to-end smoke run
    uv run check --tests-only # only the pytest suite

The smoke run executes one trial per strategy from the command line, a small recorded batch
with parallel workers, the analysis (with the R ARTool fallback when R is installed), the
browser replay export, and, when FFmpeg is installed, a video export. All output goes to a
temporary directory that is removed afterwards.
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SIMULATOR = Path(__file__).resolve().parents[2]
SMOKE_CONFIG = {
    "seeds": [0, 1],
    "swarm_sizes": [5],
    "strategies": ["non_cooperative", "centralized", "decentralized"],
    "failure_conditions": ["nominal", "random", "targeted", "coordinator"],
    "communication_radii": [2, 4, 8],
    "max_steps": {"5": 690},
    "failure_trigger": "progress",
    "movement": {"seek_weight": 1.0, "alignment_weight": 0.1, "cohesion_weight": 0.05},
    "damping_rate": 1.0,
    "d_max": 106.7,
    "sensing": {"radius": 1.2},
}


def _step(name: str, command: list[str], results: list[tuple[str, str, float]], *,
          quiet: bool = False) -> bool:
    print(f"\n==> {name}\n    {' '.join(command)}", flush=True)
    start = time.monotonic()
    completed = subprocess.run(command, cwd=SIMULATOR, stdout=subprocess.DEVNULL if quiet else None)
    elapsed = time.monotonic() - start
    status = "passed" if completed.returncode == 0 else f"FAILED (exit {completed.returncode})"
    results.append((name, status, elapsed))
    return completed.returncode == 0


def _artool_available() -> bool:
    if shutil.which("Rscript") is None:
        return False
    check = subprocess.run(["Rscript", "-e", "quit(status = !requireNamespace('ARTool', quietly = TRUE))"],
                           capture_output=True)
    return check.returncode == 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the simulator test suite and an end-to-end smoke run")
    parser.add_argument("--tests-only", action="store_true", help="run only the pytest suite")
    parser.add_argument("--workers", type=int, default=0,
                        help="worker processes for the smoke batch (default 0: all CPU cores)")
    args = parser.parse_args()
    python = sys.executable
    results: list[tuple[str, str, float]] = []
    _step("Test suite", [python, "-m", "pytest", "-q"], results)
    if not args.tests_only:
        with tempfile.TemporaryDirectory(prefix="drone-swarm-check-") as directory:
            root = Path(directory)
            for strategy in ("non_cooperative", "centralized", "decentralized"):
                _step(f"Single {strategy} trial", [
                    python, "-m", "drone_swarm_sim", "--strategy", strategy, "--seed", "0", "--drones", "5",
                    "--steps", "690", "--damping-rate", "1", "--failure", "targeted",
                ], results, quiet=True)
            config = root / "smoke.json"
            config.write_text(json.dumps(SMOKE_CONFIG), encoding="utf-8")
            batch = root / "batch"
            if _step("Recorded smoke batch (40 trials)", [
                python, "-m", "drone_swarm_sim.experiments.batch", "--config", str(config),
                "--output", str(batch), "--record", "--workers", str(args.workers),
            ], results):
                # The working tree may hold uncommitted changes, so allow dirty-code rows here.
                _step("Analysis" + ("" if _artool_available() else " (R ARTool not installed: fallback skipped)"), [
                    python, "-m", "drone_swarm_sim.analysis.summary", "--input", str(batch / "trials.csv"),
                    "--output", str(root / "analysis"), "--inferential", "--power-check", "--allow-dirty",
                ], results)
                _step("Browser replay export", [
                    python, "-m", "drone_swarm_sim.visualization.replay", "--batch", str(batch), "--trial", "7",
                    "--output", str(root / "replay.html"),
                ], results)
                if shutil.which("ffmpeg"):
                    _step("Video export", [
                        python, "-m", "drone_swarm_sim.visualization.video", "--batch", str(batch), "--trial", "7",
                        "--output", str(root / "video.mp4"),
                    ], results)
                else:
                    results.append(("Video export", "skipped (FFmpeg not installed)", 0.0))
    print("\nSummary")
    for name, status, elapsed in results:
        print(f"  {status:<36} {elapsed:6.1f} s  {name}")
    if any(status.startswith("FAILED") for _, status, _ in results):
        sys.exit(1)


if __name__ == "__main__":
    main()
