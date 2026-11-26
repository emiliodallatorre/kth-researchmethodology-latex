"""Prepare explicitly specified one-factor-at-a-time sensitivity batches."""

import argparse
import copy
import hashlib
import json
import math
from dataclasses import asdict
from pathlib import Path
from typing import Any

from drone_swarm_sim.experiments.batch import BatchConfig, COMMUNICATION_RADII, STRATEGIES

PARAMETERS = {
    "sigma": ("sensing", "sigma"),
    "sensing_radius": ("sensing", "radius"),
    "timeout_steps": (None, "timeout_steps"),
    "seek_weight": ("movement", "seek_weight"),
}


def _normalized(base: BatchConfig) -> dict[str, Any]:
    return {
        "seeds": list(base.seeds), "swarm_sizes": list(base.swarm_sizes),
        "strategies": list(base.strategies), "failure_conditions": list(base.failure_conditions),
        "communication_radii": list(base.communication_radii),
        "max_steps": {str(key): value for key, value in base.max_steps.items()},
        "failure_trigger": base.failure_trigger,
        "failure_steps": {str(key): value for key, value in base.failure_steps.items()},
        "sensing": asdict(base.sensing), "movement": asdict(base.movement),
        "damping_rate": base.damping_rate,
        "heartbeat_steps": base.heartbeat_steps, "timeout_steps": base.timeout_steps,
        "d_max": base.d_max,
    }


def prepare_sweep(base_data: dict[str, Any], values: dict[str, Any]) -> list[tuple[str, str, float | int | None, dict]]:
    base = BatchConfig.from_dict(base_data)
    if (base.swarm_sizes != (10,) or len(base.seeds) != 10 or set(base.strategies) != set(STRATEGIES)
            or set(base.failure_conditions) != {"nominal", "targeted"}
            or set(base.communication_radii) != set(COMMUNICATION_RADII)):
        raise ValueError("sensitivity base must contain N=10, 10 seeds, all strategies, nominal/targeted "
                         f"and radii {'/'.join(f'{radius:g}' for radius in COMMUNICATION_RADII)}")
    if not isinstance(values, dict) or set(values) != set(PARAMETERS):
        raise ValueError(f"sweep values must specify exactly {sorted(PARAMETERS)}")
    normalized = _normalized(base)
    variants: list[tuple[str, str, float | int | None, dict]] = [
        ("baseline.json", "baseline", None, normalized)
    ]
    for parameter, (section, field_name) in PARAMETERS.items():
        candidates = values[parameter]
        if not isinstance(candidates, list) or not candidates:
            raise ValueError(f"{parameter} must contain a non-empty list")
        if any(type(value) not in (int, float) or not math.isfinite(value) for value in candidates):
            raise ValueError(f"{parameter} values must be finite numbers")
        if len(set(candidates)) != len(candidates):
            raise ValueError(f"{parameter} values must be distinct")
        original = normalized[field_name] if section is None else normalized[section][field_name]
        if any(value == original for value in candidates):
            raise ValueError(f"{parameter} variants must differ from the baseline")
        if parameter == "timeout_steps" and any(type(value) is not int for value in candidates):
            raise ValueError("timeout_steps variants must be integers")
        for index, value in enumerate(candidates, start=1):
            variant = copy.deepcopy(normalized)
            if section is None:
                variant[field_name] = value
            else:
                variant[section][field_name] = value
            BatchConfig.from_dict(variant)
            variants.append((f"{parameter}-{index}.json", parameter, value, variant))
    return variants


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare one-factor-at-a-time sensitivity configurations")
    parser.add_argument("--base", type=Path, required=True, help="reviewed base batch configuration")
    parser.add_argument("--values", type=Path, required=True, help="explicit parameter values as JSON")
    parser.add_argument("--output", type=Path, required=True, help="new configuration directory")
    args = parser.parse_args()
    base = json.loads(args.base.read_text(encoding="utf-8"))
    values = json.loads(args.values.read_text(encoding="utf-8"))
    variants = prepare_sweep(base, values)
    args.output.mkdir(parents=True, exist_ok=False)
    index = []
    for filename, parameter, value, config in variants:
        content = json.dumps(config, sort_keys=True, indent=2, allow_nan=False) + "\n"
        (args.output / filename).write_text(content, encoding="utf-8")
        index.append({"file": filename, "parameter": parameter, "value": value,
                      "configuration_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest()})
    (args.output / "index.json").write_text(json.dumps(index, indent=2, sort_keys=True) + "\n",
                                             encoding="utf-8")
    print(f"Prepared {len(variants)} sensitivity configurations in {args.output}")


if __name__ == "__main__":
    main()
