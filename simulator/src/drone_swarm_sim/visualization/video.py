"""Render recorded research trials with auction awards and cartoon failure bursts."""

import argparse
from pathlib import Path

import numpy as np

from drone_swarm_sim.visualization.replay import Replay, load_replay


def render_video(replay: Replay, output: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.animation import FFMpegWriter
    from matplotlib.collections import LineCollection
    from matplotlib.patches import Polygon

    if output.exists():
        raise FileExistsError(output)
    if not FFMpegWriter.isAvailable():
        raise RuntimeError("FFmpeg is required to export a replay video")
    for event in replay.events:
        if event["kind"] == "failure" and event["drone_id"] is not None and "position" not in event:
            raise ValueError("Failure position is missing; record a new trial before exporting")
    targets = np.asarray(replay.targets)
    positions = np.asarray([
        [point if point is not None else [np.nan, np.nan] for point in frame]
        for frame in replay.positions
    ])
    finite_points = positions[np.isfinite(positions).all(axis=2)]
    points = np.concatenate((finite_points, targets))
    lo, hi = points.min(axis=0) - 1.5, points.max(axis=0) + 1.5
    colors = plt.get_cmap("tab10")(np.arange(positions.shape[1]) % 10)
    fps = 12
    frame_indices = []
    pause_steps = {
        event["step"] for event in replay.events
        if event["kind"] == "failure"
        or (event["kind"] == "auction" and event["reauction"])
    }
    pauses = {min(int(np.searchsorted(replay.steps, step)), len(replay.steps) - 1)
              for step in pause_steps}
    for index in range(len(replay.steps)):
        frame_indices.append(index)
        if index == 0 or index in pauses:
            frame_indices.extend([index] * fps)
    frame_indices.extend([len(replay.steps) - 1] * (2 * fps))

    output.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(10, 7), facecolor="#f5f7fb")
    fig.subplots_adjust(top=0.72, bottom=0.16)
    ax.set_facecolor("#f5f7fb")
    ax.set(xlim=(lo[0], hi[0]), ylim=(lo[1], hi[1]), aspect="equal",
           xlabel="x (simulation units)", ylabel="y (simulation units)")
    ax.grid(alpha=0.15)
    fig.suptitle(f"{replay.metadata['strategy'].replace('_', ' ').capitalize()} allocation",
                 fontsize=19, fontweight="bold")
    status = fig.text(0.5, 0.89, "", ha="center", fontsize=11)
    recovery = fig.text(0.5, 0.84, "", ha="center", fontsize=11, color="#a34f17")
    award_text = fig.text(0.5, 0.79, "", ha="center", fontsize=10)
    fig.text(0.5, 0.025, "Failure burst is a visual effect | Survivors continue localizing targets",
             ha="center", fontsize=10, color="#586174")
    ax.scatter(*targets.T, marker="x", s=50, c="#a67a2e", label="Target")
    completed = ax.scatter([], [], marker="s", s=40, c="#249979", label="Localized")
    affected = ax.scatter([], [], facecolors="none", edgecolors="#d14b32", s=150,
                          linewidths=1.4, label="Failed drone's unfinished tasks")
    drones = ax.scatter([], [], marker="D", s=40, zorder=5, label="Active drone")
    links = LineCollection([], linestyles="dashed", linewidths=1, alpha=0.65)
    ax.add_collection(links)
    labels = [ax.text(0, 0, f"D{drone}", fontsize=8, color=colors[drone])
              for drone in range(positions.shape[1])]
    for target, point in enumerate(targets):
        ax.text(point[0] + 0.15, point[1] + 0.15, f"T{target}", fontsize=8, color="#7e6332")
    fig.legend(loc="lower center", bbox_to_anchor=(0.5, 0.055), ncol=2, frameon=False)
    assignments, owners, done, failed, affected_tasks, reassigned = {}, {}, set(), set(), set(), set()
    cursor = 0
    burst_events = []
    patches = []
    angles = np.linspace(0, 2 * np.pi, 16, endpoint=False)
    try:
        with FFMpegWriter(fps=fps, codec="libx264", extra_args=[
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        ]).saving(fig, output, dpi=120) as writer:
            for frame, index in enumerate(frame_indices):
                step = replay.steps[index]
                while cursor < len(replay.events) and replay.events[cursor]["step"] <= step:
                    event = replay.events[cursor]
                    if event["kind"] == "assignment":
                        assignments[event["drone_id"]] = event["target"]
                    elif event["kind"] == "auction":
                        owners[event["target"]] = event["owner"]
                        award_text.set_text(
                            f"{'Re-auction' if event['reauction'] else 'Auction'}: "
                            f"T{event['target']} awarded to D{event['owner']} "
                            f"with bid {event['bid']:.2f}"
                        )
                        if event["reauction"] and event["target"] in affected_tasks:
                            reassigned.add(event["target"])
                    elif event["kind"] == "completion":
                        done.add(event["target"])
                    elif event["kind"] == "failure" and event["drone_id"] is not None:
                        drone = event["drone_id"]
                        failed.add(drone)
                        affected_tasks.update(target for target, owner in owners.items()
                                              if owner == drone and target not in done)
                        burst_events.append((frame, event["position"]))
                        recovery.set_text(f"D{drone} failed at time {event['time']:.2f} | "
                                          "Waiting for timeout and re-auction")
                    elif (event["kind"] == "detection" and event["drone_id"] in failed
                          and not reassigned):
                        recovery.set_text(f"Failure detected: {event['source'].replace('_', ' ')}")
                    cursor += 1
                if reassigned:
                    recovery.set_text(
                        f"{len(reassigned)}/{len(affected_tasks)} affected tasks re-awarded to survivors"
                    )
                for patch in patches:
                    patch.remove()
                patches.clear()
                for birth, center in burst_events:
                    age = (frame - birth) / (1.2 * fps)
                    if age >= 1:
                        continue
                    radii = np.tile([0.35, 0.16], 8) * (1 + 2.5 * age)
                    vertices = np.asarray(center) + radii[:, None] * np.column_stack(
                        (np.cos(angles), np.sin(angles))
                    )
                    patch = Polygon(vertices, facecolor="#ffd35a", edgecolor="#ef7b36",
                                    linewidth=2, alpha=1 - age, zorder=8)
                    ax.add_patch(patch)
                    patches.append(patch)
                active = [drone for drone, point in enumerate(positions[index])
                          if np.isfinite(point).all() and drone not in failed]
                drones.set_offsets(positions[index, active])
                drones.set_facecolors(colors[active])
                completed.set_offsets(targets[sorted(done)])
                affected.set_offsets(targets[sorted(affected_tasks - done)])
                moving = [drone for drone in active
                          if assignments.get(drone) is not None and assignments[drone] not in done]
                links.set_segments([(positions[index, drone], targets[assignments[drone]])
                                    for drone in moving])
                links.set_colors(colors[moving])
                for drone, label in enumerate(labels):
                    label.set_visible(drone in active)
                    if drone in active:
                        label.set_position(positions[index, drone] + np.array([0.15, 0.15]))
                status.set_text(
                    f"Time {replay.times[index]:.2f} | {len(active)} active drones | "
                    f"{len(done)}/{len(targets)} targets localized"
                )
                ax.set_title(f"Seed {replay.metadata['seed']} | Communication radius "
                             f"{replay.metadata['R_c']} | Recorded simulation", fontsize=10)
                writer.grab_frame()
    finally:
        plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", required=True, type=Path)
    parser.add_argument("--trial", type=int, default=1)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    render_video(load_replay(args.batch, args.trial), args.output)
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
