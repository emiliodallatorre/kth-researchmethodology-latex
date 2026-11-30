"""Render recorded trials side by side on a shared simulated clock.

Usage:
    python -m drone_swarm_sim.visualization.compare --batch results/showcase \
        --trials 1 2 4 --until 26 --output results/showcase/comparison.mp4
"""

import argparse
from pathlib import Path

import numpy as np

from drone_swarm_sim.strategies.centralized import STATION_POSITION
from drone_swarm_sim.visualization.replay import Replay, load_replay

STRATEGY_COLORS = {
    "non_cooperative": "#257de0",
    "centralized": "#f47230",
    "decentralized": "#00b894",
}
SECONDS_PER_FRAME = 0.1
FPS = 15


def _positions(replay: Replay) -> np.ndarray:
    return np.asarray([
        [point if point is not None else [np.nan, np.nan] for point in frame]
        for frame in replay.positions
    ], dtype=float)


def _interpolate(times: np.ndarray, positions: np.ndarray, time: float) -> np.ndarray:
    """Positions at a simulated time, linear between recorded frames."""
    if time <= times[0]:
        return positions[0]
    if time >= times[-1]:
        return positions[-1]
    index = int(np.searchsorted(times, time, side="right")) - 1
    weight = (time - times[index]) / (times[index + 1] - times[index])
    current, following = positions[index], positions[index + 1]
    blended = current + weight * (following - current)
    # A drone that disappears keeps its last position until the next frame.
    return np.where(np.isfinite(blended), blended, current)


def _label(replay: Replay) -> str:
    strategy = replay.metadata["strategy"]
    name = strategy.replace("_", "-").capitalize()
    if strategy == "decentralized" and replay.metadata.get("R_c"):
        name += f" ($R_c$ = {float(replay.metadata['R_c']):g})"
    if strategy == "centralized" and replay.metadata.get("station_range"):
        name += f" (station range {float(replay.metadata['station_range']):g})"
    return name


def _station_range(replay: Replay) -> float | None:
    value = replay.metadata.get("station_range")
    return float(value) if value else None


def render_comparison(replays: list[Replay], output: Path, until: float) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.animation import FFMpegWriter
    from matplotlib.collections import LineCollection

    if output.exists():
        raise FileExistsError(output)
    if not FFMpegWriter.isAvailable():
        raise RuntimeError("FFmpeg is required to export a comparison video")
    seeds = {replay.metadata["seed"] for replay in replays}
    conditions = {replay.metadata["failure_condition"] for replay in replays}
    if len(seeds) != 1 or len(conditions) != 1:
        raise ValueError("Compared trials must share the seed and the failure condition")

    data = []
    for replay in replays:
        positions = _positions(replay)
        targets = np.asarray(replay.targets)
        events = sorted(replay.events, key=lambda event: event["step"])
        step_time = replay.times[1] / replay.steps[1] if len(replay.steps) > 1 else 0.08
        data.append((replay, np.asarray(replay.times), positions, targets, events, step_time))

    all_points = np.concatenate([
        np.concatenate((positions[np.isfinite(positions).all(axis=2)], targets))
        for _, _, positions, targets, _, _ in data
    ] + [np.asarray([STATION_POSITION]) for replay in replays if _station_range(replay)])
    lo, hi = all_points.min(axis=0) - 1.5, all_points.max(axis=0) + 1.5

    output.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(len(replays), 1, figsize=(12, 9), facecolor="white")
    fig.subplots_adjust(left=0.2, right=0.98, top=0.88, bottom=0.07, hspace=0.12)
    metadata = replays[0].metadata
    drones_count = len(data[0][2][0])
    if metadata.get("failure_fraction"):
        failure_text = (f"{float(metadata['failure_fraction']):.0%} of the drones fail "
                        "during the mission")
    else:
        failure_text = f"{metadata['failure_condition']} failure after a third of the targets"
    fig.suptitle(f"Seed {metadata['seed']}, {drones_count} drones, {failure_text}",
                 fontsize=17, fontweight="bold")
    clock = fig.text(0.5, 0.915, "", ha="center", fontsize=13)
    fig.text(0.5, 0.03,
             "Dots: drones, lines: current assignment, x: target, square: localized target, "
             "red ring: failed drone's unfinished target, hollow dot: out of the station's range",
             ha="center", fontsize=10, color="#586174")

    panels = []
    for ax, (replay, _, positions, targets, _, _) in zip(axes, data):
        color = STRATEGY_COLORS.get(replay.metadata["strategy"], "#333333")
        ax.set(xlim=(lo[0], hi[0]), ylim=(lo[1], hi[1]), aspect="equal", xticks=[], yticks=[])
        for spine in ax.spines.values():
            spine.set_color(color)
            spine.set_linewidth(2)
        ax.text(-0.02, 0.62, _label(replay).replace(" (", "\n("), transform=ax.transAxes,
                ha="right", va="center", fontsize=13, fontweight="bold", color=color)
        ax.scatter(*targets.T, marker="x", s=36, c="#a67a2e", zorder=2)
        station_range = _station_range(replay)
        if station_range:
            ax.add_patch(plt.Circle(STATION_POSITION, station_range, fill=True, facecolor=color,
                                    alpha=0.07, edgecolor=color, linestyle="--", linewidth=1.2,
                                    zorder=1))
            ax.scatter(*STATION_POSITION, marker="^", s=120, c=color, edgecolors="black",
                       linewidths=0.8, zorder=6)
            ax.text(STATION_POSITION[0], STATION_POSITION[1] - 1.3, "station", ha="center",
                    va="top", fontsize=9, color=color)
        panels.append({
            "ax": ax,
            "color": color,
            "done": ax.scatter([], [], marker="s", s=60, c="#249979", zorder=3),
            "orphaned": ax.scatter([], [], facecolors="none", edgecolors="#d14b32",
                                   s=170, linewidths=1.6, zorder=4),
            "drones": ax.scatter([], [], s=42, c=color, edgecolors="white",
                                 linewidths=0.6, zorder=5),
            "unreachable": ax.scatter([], [], s=42, facecolors="white", edgecolors=color,
                                      linewidths=1.4, zorder=5),
            "station_range": _station_range(replay),
            "failed": ax.scatter([], [], marker="X", s=110, c="#d14b32", zorder=6),
            "links": ax.add_collection(LineCollection([], linestyles="dashed",
                                                      linewidths=0.9, colors=color,
                                                      alpha=0.55)),
            "status": ax.text(-0.02, 0.38, "", transform=ax.transAxes, ha="right",
                              va="center", fontsize=11),
            "note": ax.text(0.02, 0.05, "", transform=ax.transAxes, ha="left",
                            fontsize=11, color="#a34f17", fontweight="bold"),
            "state": {"cursor": 0, "assignments": {}, "owners": {}, "done": set(),
                      "failed": {}, "orphaned": set(), "failure_time": None,
                      "finished": None},
        })

    frames = int(round(until / SECONDS_PER_FRAME)) + 1
    hold = 2 * FPS
    try:
        with FFMpegWriter(fps=FPS, codec="libx264", extra_args=[
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        ]).saving(fig, output, dpi=120) as writer:
            for frame in range(frames + hold):
                time = min(frame, frames - 1) * SECONDS_PER_FRAME
                clock.set_text(f"Simulated time {time:5.1f} s")
                for panel, (replay, times, positions, targets, events, step_time) in zip(
                    panels, data
                ):
                    state = panel["state"]
                    while (state["cursor"] < len(events)
                           and events[state["cursor"]]["step"] * step_time <= time + 1e-9):
                        event = events[state["cursor"]]
                        kind = event["kind"]
                        if kind == "assignment":
                            state["assignments"][event["drone_id"]] = event["target"]
                        elif kind == "claim":
                            state["owners"][event["target"]] = event["owner"]
                            state["assignments"][event["owner"]] = event["target"]
                        elif kind == "completion":
                            state["done"].add(event["target"])
                        elif kind == "failure" and event.get("drone_id") is not None:
                            drone = event["drone_id"]
                            state["failed"][drone] = event.get("position")
                            state["failure_time"] = event["step"] * step_time
                            target = state["assignments"].get(drone)
                            if target is not None and target not in state["done"]:
                                state["orphaned"].add(target)
                        state["cursor"] += 1
                    if (state["finished"] is None
                            and len(state["done"]) == len(targets)):
                        state["finished"] = time
                    current = _interpolate(times, positions, time)
                    active = [drone for drone in range(len(current))
                              if np.isfinite(current[drone]).all()
                              and drone not in state["failed"]]
                    reach = panel["station_range"]
                    if reach:
                        distance = np.linalg.norm(current - np.asarray(STATION_POSITION), axis=1)
                        far = [drone for drone in active if distance[drone] > reach]
                        active_near = [drone for drone in active if distance[drone] <= reach]
                    else:
                        far, active_near = [], active
                    panel["drones"].set_offsets(current[active_near] if active_near
                                                else np.empty((0, 2)))
                    panel["unreachable"].set_offsets(current[far] if far else np.empty((0, 2)))
                    failed_points = [point for point in state["failed"].values()
                                     if point is not None]
                    panel["failed"].set_offsets(np.asarray(failed_points)
                                                if failed_points else np.empty((0, 2)))
                    done = sorted(state["done"])
                    panel["done"].set_offsets(targets[done] if done else np.empty((0, 2)))
                    orphaned = sorted(state["orphaned"] - state["done"])
                    panel["orphaned"].set_offsets(targets[orphaned] if orphaned
                                                  else np.empty((0, 2)))
                    segments = [
                        (current[drone], targets[state["assignments"][drone]])
                        for drone in active
                        if state["assignments"].get(drone) is not None
                        and state["assignments"][drone] not in state["done"]
                    ]
                    panel["links"].set_segments(segments)
                    panel["status"].set_text(
                        f"{len(state['done'])}/{len(targets)} targets\nlocalized"
                    )
                    if state["finished"] is not None:
                        panel["note"].set_text(f"Mission complete at {state['finished']:.1f} s")
                    elif (state["failure_time"] is not None and orphaned
                          and time - state["failure_time"] > 3.0):
                        panel["note"].set_text("Failed drone's target is still unassigned")
                    elif state["failure_time"] is not None:
                        panel["note"].set_text(
                            f"Drone failed at {state['failure_time']:.1f} s"
                        )
                writer.grab_frame()
    finally:
        plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--batch", required=True, type=Path)
    parser.add_argument("--trials", required=True, type=int, nargs="+")
    parser.add_argument("--until", type=float, default=30.0,
                        help="simulated seconds to show")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    replays = [load_replay(args.batch, trial) for trial in args.trials]
    render_comparison(replays, args.output, args.until)
    print(args.output)


if __name__ == "__main__":
    main()
