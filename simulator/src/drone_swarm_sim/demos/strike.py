"""Illustrative auction demo where drones are consumed on their targets and some fail mid-air."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

import numpy as np
from swarm_sim.config import SimulationConfig
from swarm_sim.formation import offsets_for

from drone_swarm_sim.sim.world import FloatArray, Scenario

DAMPING_RATE = 1.5


@dataclass
class StrikeDemo:
    targets: FloatArray
    positions: FloatArray
    assignments: list[dict[int, int]]
    events: list[dict[str, Any]]
    dt: float
    arrival_radius: float
    failure_steps: tuple[int, ...]


def _auction(scenario: Scenario, owners: dict[int, int], open_targets: list[int],
             step: int, kind: str) -> list[dict[str, Any]]:
    """Greedy single-item auctions: each free drone may win one target, lowest distance bid first."""
    awards = []
    free = [drone for drone in scenario.active_ids if drone not in owners]
    while free and open_targets:
        positions = scenario.world.swarm.positions
        bids = [
            (float(np.linalg.norm(positions[scenario.active_ids.index(drone)] - scenario.targets[target])),
             drone, target)
            for drone in free for target in open_targets
        ]
        bid, drone, target = min(bids)
        owners[drone] = target
        free.remove(drone)
        open_targets.remove(target)
        awards.append({"type": "award", "kind": kind, "step": step, "drone": drone,
                       "target": target, "bid": bid})
    return awards


def simulate_strikes(targets: int = 11, spares: int = 2, failures: int = 3, seed: int = 100,
                     max_steps: int = 3000, arrival_radius: float = 0.2,
                     failure_steps: tuple[int, ...] | None = None) -> StrikeDemo:
    if targets < 1 or spares < 0 or failures < 0 or max_steps < 1 or arrival_radius <= 0:
        raise ValueError("invalid demo parameters")
    if failure_steps is None:
        failure_steps = tuple(40 + 40 * index for index in range(failures))
    if len(failure_steps) != failures or list(failure_steps) != sorted(set(failure_steps)):
        raise ValueError("failure_steps must be strictly increasing, one per failure")
    drones = targets + spares
    rng = np.random.default_rng(seed)
    scenario = Scenario.create(
        drones, seed, SimulationConfig(seek_weight=1.0, alignment_weight=0.0, cohesion_weight=0.0)
    )
    scenario.targets = offsets_for("grid", targets, spacing=2.2) + np.array([10.0, 0.0])
    owners: dict[int, int] = {}
    unowned = list(range(targets))
    events = _auction(scenario, owners, unowned, 0, "initial")
    samples: list[FloatArray] = []
    history: list[dict[int, int]] = []

    def sample() -> None:
        positions = np.full((drones, 2), np.nan)
        positions[scenario.active_ids] = scenario.world.swarm.positions
        samples.append(positions)
        history.append(dict(owners))

    sample()
    pending_failures = list(failure_steps)
    for step in range(1, max_steps + 1):
        # Damping prevents the point-mass seek controller from orbiting its destination.
        scenario.world.swarm.velocities *= np.exp(-DAMPING_RATE * scenario.world.config.dt)
        scenario.step(owners)
        if pending_failures and step == pending_failures[0]:
            pending_failures.pop(0)
            candidates = sorted(owners)
            if not candidates:
                raise RuntimeError(f"No drone in flight to fail at step {step}")
            drone = int(rng.choice(candidates))
            position = scenario.world.swarm.positions[scenario.active_ids.index(drone)].copy()
            target = owners.pop(drone)
            scenario.remove_drone(drone)
            unowned.append(target)
            events.append({"type": "failure", "step": step, "drone": drone, "target": target,
                           "position": position.tolist()})
            awards = _auction(scenario, owners, unowned, step, "reauction")
            events.extend(awards)
            if not awards:
                events.append({"type": "unassigned", "step": step, "target": target})
        for index, drone in reversed(list(enumerate(scenario.active_ids))):
            if drone not in owners:
                continue
            position = scenario.world.swarm.positions[index]
            target = owners[drone]
            if np.linalg.norm(position - scenario.targets[target]) <= arrival_radius:
                events.append({"type": "strike", "step": step, "drone": drone, "target": target,
                               "position": position.tolist()})
                del owners[drone]
                scenario.remove_drone(drone)
        sample()
        if not owners and not pending_failures:
            break
    else:
        raise RuntimeError(f"Demo did not finish after {max_steps} steps")
    return StrikeDemo(scenario.targets, np.asarray(samples), history, events,
                      scenario.world.config.dt, arrival_radius, tuple(failure_steps))


def render_video(demo: StrikeDemo, output: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.animation import FFMpegWriter
    from matplotlib.collections import LineCollection
    from matplotlib.patches import Polygon

    if not FFMpegWriter.isAvailable():
        raise RuntimeError("FFmpeg is required to render the strike demo")
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    fps, stride, burst_frames, pause_frames = 20, 2, 16, 24
    points = np.concatenate((demo.positions[0], demo.targets))
    lo, hi = points.min(axis=0) - 2, points.max(axis=0) + 2
    fig, ax = plt.subplots(figsize=(10, 6.4), facecolor="#f5f7fb")
    fig.subplots_adjust(top=0.78, bottom=0.18)
    ax.set_facecolor("#f5f7fb")
    ax.set(xlim=(lo[0], hi[0]), ylim=(lo[1], hi[1]), aspect="equal",
           xlabel="x (simulation units)", ylabel="y (simulation units)")
    ax.grid(alpha=0.15)
    drones_total = demo.positions.shape[1]
    failures = [event for event in demo.events if event["type"] == "failure"]
    fig.suptitle("Auction allocation with mid-air failures", fontsize=19, fontweight="bold")
    fig.text(0.5, 0.875,
             f"{drones_total} drones | {len(demo.targets)} targets | {len(failures)} mid-air failures"
             " | One target per drone, drone consumed on arrival",
             ha="center", fontsize=10.5)
    caption = fig.text(0.5, 0.835, "", ha="center", fontsize=11, color="#8a2a2a",
                       fontweight="bold")
    fig.text(0.5, 0.03, "Illustrative variant, not a localization experiment",
             ha="center", fontsize=9.5, color="#586174")
    open_targets = ax.scatter([], [], marker="x", s=60, c="#b57a24", label="Open target")
    hit_targets = ax.scatter([], [], marker="s", s=48, c="#249979", label="Hit target")
    lost_targets = ax.scatter([], [], marker="X", s=110, c="#c23b3b", zorder=6,
                              label="No drone left")
    busy = ax.scatter([], [], marker="D", s=35, c="#3266b5", zorder=5, label="Assigned drone")
    idle = ax.scatter([], [], marker="D", s=35, facecolors="none", edgecolors="#3266b5",
                      zorder=5, label="Spare drone")
    arms = LineCollection([], colors="#3266b5", linewidths=1.4, zorder=4)
    links = LineCollection([], colors="#96accb", linestyles="dashed", linewidths=0.7, alpha=0.6)
    ax.add_collection(arms)
    ax.add_collection(links)
    fig.legend(loc="lower center", bbox_to_anchor=(0.5, 0.06), ncol=5, frameon=False,
               fontsize=9)
    angles = np.linspace(0, 2 * np.pi, 16, endpoint=False)
    steps = list(range(0, len(demo.positions), stride))
    if steps[-1] != len(demo.positions) - 1:
        steps.append(len(demo.positions) - 1)
    event_steps = {event["step"] for event in demo.events if event["type"] in {"failure", "unassigned"}}
    expanded: list[int] = []
    previous = -1
    for step in steps:
        expanded.append(step)
        if any(previous < event_step <= step for event_step in event_steps):
            expanded.extend([step] * pause_frames)
        previous = step
    expanded.extend([expanded[-1]] * (3 * fps))
    bursts = []
    birth: dict[int, int] = {}
    try:
        with FFMpegWriter(
            fps=fps, codec="libx264",
            extra_args=["-pix_fmt", "yuv420p", "-movflags", "+faststart"],
        ).saving(fig, output, dpi=120) as writer:
            for frame, step in enumerate(expanded):
                for burst in bursts:
                    burst.remove()
                bursts.clear()
                happened = [event for event in demo.events if event["step"] <= step]
                hit = {event["target"] for event in happened if event["type"] == "strike"}
                lost = {event["target"] for event in happened if event["type"] == "unassigned"}
                for number, event in enumerate(demo.events):
                    if event["type"] not in {"failure", "strike"} or event["step"] > step:
                        continue
                    birth.setdefault(number, frame)
                    age = frame - birth[number]
                    if age >= burst_frames:
                        continue
                    progress = age / burst_frames
                    center = np.asarray(event["position"])
                    if event["type"] == "strike":
                        radii = np.tile([0.4, 0.18], 8) * (1 + 2.4 * progress)
                        colors = ("#ffd35a", "#ef7b36")
                    else:
                        radii = np.tile([0.55, 0.28], 8) * (1 + 3.0 * progress)
                        colors = ("#e2504c", "#5b2020")
                    vertices = center + radii[:, None] * np.column_stack(
                        (np.cos(angles), np.sin(angles))
                    )
                    burst = Polygon(vertices, facecolor=colors[0], edgecolor=colors[1],
                                    linewidth=1.8, alpha=1 - progress, zorder=7)
                    ax.add_patch(burst)
                    bursts.append(burst)
                positions = demo.positions[step]
                owners = demo.assignments[step]
                active = np.flatnonzero(np.isfinite(positions).all(axis=1))
                assigned = [int(drone) for drone in active if int(drone) in owners]
                spare = [int(drone) for drone in active if int(drone) not in owners]
                busy.set_offsets(positions[assigned].reshape(-1, 2))
                idle.set_offsets(positions[spare].reshape(-1, 2))
                arms.set_segments([
                    (position - delta, position + delta)
                    for position in positions[assigned]
                    for delta in (np.array([0.18, 0.18]), np.array([0.18, -0.18]))
                ])
                links.set_segments([
                    (positions[drone], demo.targets[owners[drone]]) for drone in assigned
                ])
                remaining = [t for t in range(len(demo.targets)) if t not in hit and t not in lost]
                open_targets.set_offsets(demo.targets[remaining].reshape(-1, 2))
                hit_targets.set_offsets(demo.targets[sorted(hit)].reshape(-1, 2))
                lost_targets.set_offsets(demo.targets[sorted(lost)].reshape(-1, 2))
                recent = [event for event in happened
                          if event["type"] in {"failure", "award", "unassigned"}
                          and event.get("kind") != "initial"
                          and step - event["step"] <= 60]
                lines = []
                for event in recent:
                    if event["type"] == "failure":
                        lines.append(f"Drone {event['drone']} failed mid-air: T{event['target']} re-auctioned")
                    elif event["type"] == "award":
                        lines.append(f"T{event['target']} won by spare drone {event['drone']}")
                    else:
                        lines.append(f"T{event['target']} has no free drone left")
                caption.set_text(" | ".join(lines[-2:]))
                failed = sum(1 for event in happened if event["type"] == "failure")
                ax.set_title(
                    f"Time {step * demo.dt:.1f} | {len(active)} drones flying | "
                    f"{failed} failed mid-air | {len(hit)}/{len(demo.targets)} targets hit",
                    fontsize=11.5,
                )
                writer.grab_frame()
    finally:
        plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--targets", type=int, default=11)
    parser.add_argument("--spares", type=int, default=2)
    parser.add_argument("--failures", type=int, default=3)
    parser.add_argument("--seed", type=int, default=100)
    args = parser.parse_args()
    if args.output.exists() or args.output.with_suffix(".json").exists():
        raise FileExistsError("Demo output already exists")
    demo = simulate_strikes(args.targets, args.spares, args.failures, args.seed)
    render_video(demo, args.output)
    summary = {
        "kind": "illustrative_strike_demo", "seed": args.seed,
        "drones": args.targets + args.spares, "targets": args.targets,
        "failure_steps": list(demo.failure_steps),
        "targets_hit": sum(1 for event in demo.events if event["type"] == "strike"),
        "steps": len(demo.positions) - 1, "dt": demo.dt,
        "movement": {"seek_weight": 1.0, "alignment_weight": 0.0,
                     "cohesion_weight": 0.0, "velocity_damping_rate": DAMPING_RATE},
        "arrival_radius": demo.arrival_radius, "events": demo.events,
    }
    args.output.with_suffix(".json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({key: value for key, value in summary.items() if key != "events"}))


if __name__ == "__main__":
    main()
