"""Working out what an import would change, without touching anything."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from .itunes import ItunesTrack
from .ma import LibraryTrack
from .paths import library_key
from .ratings import itunes_rating_to_stars


class Mode(str, Enum):
    """How an import treats an item Music Assistant already has a rating for."""

    FILL = "fill"  # only rate unrated tracks; report differing ratings
    OVERWRITE = "overwrite"  # iTunes wins: overwrite, and clear ratings iTunes lacks
    REPORT = "report"  # change nothing, only report what an import would do


@dataclass(frozen=True)
class Change:
    """One rating to write: stars set the rating, None clears it."""

    uri: str
    stars: float | None
    name: str = ""


@dataclass(frozen=True)
class Conflict:
    """An item rated in both places with different stars."""

    uri: str
    ma_stars: float
    itunes_stars: float
    name: str = ""


@dataclass
class Plan:
    """What an import would write, and what it would leave alone."""

    mode: Mode
    changes: list[Change] = field(default_factory=list)
    conflicts: list[Conflict] = field(default_factory=list)
    stats: dict[str, int] = field(default_factory=dict)


def build_plan(
    itunes_tracks: list[ItunesTrack],
    library_tracks: list[LibraryTrack],
    existing_ratings: dict[str, float] | None = None,
    mode: Mode = Mode.FILL,
    root: str = "music",
) -> Plan:
    """Match the rated iTunes tracks to the library and decide what to write.

    :param itunes_tracks: The rated tracks of the iTunes library.
    :param library_tracks: The tracks in the Music Assistant library.
    :param existing_ratings: The signed-in user's current star ratings, by uri.
    :param mode: How items rated in both places are treated.
    :param root: The folder name the music library sits under, on both sides.
    """
    existing = existing_ratings or {}
    index: dict[str, LibraryTrack] = {}
    for track in library_tracks:
        for path in track.paths:
            key = library_key(path, root)
            if key is not None:
                index.setdefault(key, track)

    stats = {
        "itunes_rated": len(itunes_tracks),
        "matched": 0,
        "unmatched_no_key": 0,
        "unmatched_not_in_library": 0,
        "duplicate": 0,
        "already_same": 0,
        "would_rate": 0,
        "would_clear": 0,
    }
    stars_by_uri: dict[str, tuple[float, str]] = {}
    for itunes_track in itunes_tracks:
        stars = itunes_rating_to_stars(itunes_track.rating)
        if stars is None:
            continue
        key = library_key(itunes_track.location, root)
        if key is None:
            stats["unmatched_no_key"] += 1
            continue
        track = index.get(key)
        if track is None:
            stats["unmatched_not_in_library"] += 1
            continue
        previous = stars_by_uri.get(track.uri)
        if previous is not None:
            stats["duplicate"] += 1
            stars = max(stars, previous[0])
        stars_by_uri[track.uri] = (stars, track.name)
    stats["matched"] = len(stars_by_uri)

    plan = Plan(mode=mode, stats=stats)
    for uri, (stars, name) in stars_by_uri.items():
        ma_stars = existing.get(uri)
        if ma_stars is not None and ma_stars == stars:
            stats["already_same"] += 1
            continue
        if ma_stars is not None:
            plan.conflicts.append(Conflict(uri, ma_stars, stars, name))
            if mode is not Mode.OVERWRITE:
                continue
        if mode is Mode.REPORT:
            stats["would_rate"] += 1
            continue
        plan.changes.append(Change(uri, stars, name))
        stats["would_rate"] += 1

    if mode is Mode.OVERWRITE:
        for uri, ma_stars in existing.items():
            if uri not in stars_by_uri:
                plan.changes.append(Change(uri, None))
                stats["would_clear"] += 1
    return plan
