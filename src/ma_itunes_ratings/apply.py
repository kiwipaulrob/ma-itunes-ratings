"""Applying a plan through the Music Assistant API, resumable."""

from __future__ import annotations

import json
import time
from typing import Callable

from .ma import MusicAssistant
from .plan import Plan


def load_state(path: str) -> set[str]:
    """The uris already applied, from a previous run's checkpoint."""
    try:
        with open(path, encoding="utf-8") as handle:
            return set(json.load(handle).get("applied", []))
    except FileNotFoundError:
        return set()


def save_state(path: str, applied: set[str]) -> None:
    """Write the checkpoint of applied uris."""
    with open(path, "w", encoding="utf-8") as handle:
        json.dump({"applied": sorted(applied)}, handle)


def apply_plan(
    ma: MusicAssistant,
    plan: Plan,
    state_path: str | None = None,
    pace: float = 0.0,
    limit: int | None = None,
    log: Callable[[str], None] = print,
    every: int = 500,
) -> dict[str, int]:
    """Write every change of the plan, skipping what a checkpoint holds.

    :param ma: The Music Assistant client.
    :param plan: The changes to write.
    :param state_path: Checkpoint file, so a long run can be resumed.
    :param pace: Seconds to wait after each request.
    :param limit: Stop after this many requests (for a trial run).
    :param log: Where progress lines go.
    :param every: How many applied changes between progress lines.
    """
    applied_uris = load_state(state_path) if state_path else set()
    counts = {"applied": 0, "failed": 0, "skipped": 0}
    attempted = 0
    for change in plan.changes:
        if limit is not None and attempted >= limit:
            break
        if change.uri in applied_uris:
            counts["skipped"] += 1
            continue
        attempted += 1
        try:
            ma.set_rating(change.uri, change.stars)
        except Exception as err:  # noqa: BLE001 - one bad item must not stop the run
            counts["failed"] += 1
            log(f"FAILED {change.uri}: {err}")
        else:
            counts["applied"] += 1
            applied_uris.add(change.uri)
            if state_path and counts["applied"] % 50 == 0:
                save_state(state_path, applied_uris)
            if counts["applied"] % every == 0:
                log(f"applied {counts['applied']}/{len(plan.changes)}")
        if pace:
            time.sleep(pace)
    if state_path:
        save_state(state_path, applied_uris)
    return counts
