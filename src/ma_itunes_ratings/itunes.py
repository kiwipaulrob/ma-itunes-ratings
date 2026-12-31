"""Reading the ratings out of an iTunes library.

Two inputs are supported:

* the JSON written by ``tools/extract_itl.py`` from an iTunes ``.itl`` file
  (the only current source when no XML export exists);
* an ``iTunes Music Library.xml`` export, streamed so a large library does
  not have to fit in memory.

A rating the XML marks as ``Rating Computed`` was read by iTunes from the
file's own tags rather than set on the library; Music Assistant already
imports tag ratings itself, so computed ratings are skipped unless asked for.
"""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Iterator

_VALUE_TAGS = {"string", "integer", "real", "date", "true", "false"}


@dataclass(frozen=True)
class ItunesTrack:
    """One rated iTunes track, as far as the import needs it."""

    location: str
    rating: int  # iTunes scale: 0-100, 20 points per star, 0 = unrated


def read_itl_json(path: str) -> list[ItunesTrack]:
    """Read the rated tracks from a JSON written by ``tools/extract_itl.py``."""
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    rows = data.get("tracks", []) if isinstance(data, dict) else data
    tracks = []
    for row in rows:
        location = row.get("location") or ""
        rating = int(row.get("rating") or 0)
        if location and rating > 0:
            tracks.append(ItunesTrack(location=location, rating=rating))
    return tracks


def read_itunes_xml(path: str, include_computed: bool = False) -> list[ItunesTrack]:
    """Read the rated tracks from an ``iTunes Music Library.xml`` export."""
    tracks = []
    for row in _iter_xml_tracks(path):
        rating = int(float(row.get("Rating") or 0))
        location = row.get("Location") or ""
        if not location or rating <= 0:
            continue
        if row.get("Rating Computed") == "true" and not include_computed:
            continue
        tracks.append(ItunesTrack(location=location, rating=rating))
    return tracks


def _iter_xml_tracks(path: str) -> Iterator[dict[str, str]]:
    """Yield each track dict of the plist's ``Tracks`` dict, streaming."""
    depth = 0
    tracks_depth: int | None = None
    pending_key: str | None = None
    current: dict[str, str] | None = None

    for event, elem in ET.iterparse(path, events=("start", "end")):
        if event == "start":
            depth += 1
            if tracks_depth is None:
                if pending_key == "__tracks__" and elem.tag == "dict":
                    tracks_depth = depth
                    pending_key = None
            elif elem.tag == "dict" and depth == tracks_depth + 1:
                current = {}
                pending_key = None
            continue

        # end event: the element being closed sits at `depth`
        elem_depth = depth
        depth -= 1

        if tracks_depth is None:
            if elem.tag == "key" and (elem.text or "").strip() == "Tracks":
                pending_key = "__tracks__"
            continue

        if elem.tag == "dict" and elem_depth == tracks_depth + 1 and current is not None:
            yield current
            current = None
            elem.clear()
            continue
        if elem.tag == "dict" and elem_depth == tracks_depth:
            return
        if current is not None:
            if elem.tag == "key":
                pending_key = (elem.text or "").strip()
            elif elem.tag in _VALUE_TAGS and pending_key:
                current[pending_key] = elem.text or ""
                pending_key = None
