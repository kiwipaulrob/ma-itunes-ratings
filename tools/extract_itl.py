#!/usr/bin/env python3
"""Extract the tracks and their ratings from an iTunes ``Library.itl`` file.

The binary ``.itl`` format is not public; this uses the third-party
``musicdb_parser`` project (https://github.com/nova77/musicdb_parser, MIT) to
read it. Put a checkout on ``PYTHONPATH`` and install its dependencies
(``cryptography``):

    git clone https://github.com/nova77/musicdb_parser /opt/musicdb_parser
    PYTHONPATH=/opt/musicdb_parser python3 tools/extract_itl.py \
        "/path/to/iTunes Library.itl" itl-tracks.json

The JSON this writes is what ``ma-itunes-ratings --itl-json`` reads: a
``tracks`` list carrying ``id``, ``persistent_id``, ``rating`` (0-100),
``date_added``, ``date_modified``, ``play_count``, ``title``, ``artist``,
``album`` and ``location``.

The AES key is the well-known iTunes library key (16 characters) that the
parser needs for the first part of the file; pass ``--key`` to override it.
"""

from __future__ import annotations

import argparse
import io
import json
import sys

try:
    from src.itl import parsing as itl_parsing
    from src.itl import parsing_types as parsing_types
except ImportError as err:  # pragma: no cover - depends on the environment
    raise SystemExit(
        "musicdb_parser not found. Clone https://github.com/nova77/musicdb_parser "
        "and put its checkout on PYTHONPATH."
    ) from err

DEFAULT_KEY = b"BHUILuilfghuila3"

TITLE = 0x02
ALBUM = 0x03
ARTIST = 0x04
LOCAL_PATH = 0x0B
NATIVE_PATH = 0x0D


def text_of(mhoh) -> str | None:
    """A mhoh value as text, or None."""
    value = mhoh.value
    if isinstance(value, bytes):
        value = value.decode("utf-8", "replace")
    return value if isinstance(value, str) else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("itl", help="path to the iTunes Library.itl file")
    parser.add_argument("out", help="path of the JSON file to write")
    parser.add_argument("--key", default=DEFAULT_KEY.decode(), help="decryption key")
    args = parser.parse_args(argv)

    # the parser prints a line for every block it skips; keep that off stdout
    quiet = io.StringIO()
    out, sys.stdout = sys.stdout, quiet
    try:
        raw = itl_parsing.parse_library(args.itl, key=args.key.encode(), include_unk=False)
    finally:
        sys.stdout = out

    tracks = []
    for msdh in raw.blocks:
        sub = msdh.sub_block
        if not (
            isinstance(sub, list)
            and sub
            and all(isinstance(item, parsing_types.MithTrack) for item in sub)
        ):
            continue
        for track in sub:
            row = {
                "id": track.id,
                "persistent_id": track.persistent_id,
                "rating": track.rating,
                "date_added": track.date_added,
                "date_modified": track.date_modified,
                "play_count": track.play_count,
            }
            for mhoh in track.mhohs:
                value = text_of(mhoh)
                if not value:
                    continue
                kind = int(mhoh.type) if isinstance(mhoh.type, int) else None
                if kind == TITLE:
                    row["title"] = value
                elif kind == ALBUM:
                    row["album"] = value
                elif kind == ARTIST:
                    row["artist"] = value
                elif kind == LOCAL_PATH:
                    row["location"] = value
                elif kind == NATIVE_PATH and "location" not in row:
                    row["location"] = value
            tracks.append(row)

    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump({"version": raw.version, "tracks": tracks}, handle)
    print(f"wrote {len(tracks)} tracks to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
