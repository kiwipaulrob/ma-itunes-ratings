"""Command line entry point for ma-itunes-ratings."""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Sequence

from . import __version__
from .apply import apply_plan
from .itunes import ItunesTrack, read_itl_json, read_itunes_xml
from .ma import MusicAssistant, MusicAssistantError
from .plan import Mode, build_plan
from .report import write_report


def build_parser() -> argparse.ArgumentParser:
    """The command line options."""
    parser = argparse.ArgumentParser(
        prog="ma-itunes-ratings",
        description=(
            "Import song star ratings from an iTunes library into Music "
            "Assistant. A run without --apply only reports what it would do."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--ma-url",
        default=os.environ.get("MA_URL"),
        help="Music Assistant URL (default: $MA_URL)",
    )
    parser.add_argument(
        "--token",
        default=os.environ.get("MA_TOKEN"),
        help="Music Assistant API token (default: $MA_TOKEN)",
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--itl-json",
        help="JSON written by tools/extract_itl.py from an iTunes Library.itl",
    )
    source.add_argument(
        "--itunes-xml",
        help="an iTunes Music Library.xml export",
    )
    parser.add_argument(
        "--xml-include-computed",
        action="store_true",
        help="also import ratings the XML marks as Rating Computed (read from file tags)",
    )
    parser.add_argument(
        "--mode",
        choices=[mode.value for mode in Mode],
        default=Mode.FILL.value,
        help=(
            "fill: rate unrated tracks only (default); overwrite: iTunes "
            "wins and ratings iTunes lacks are cleared; report: change nothing"
        ),
    )
    parser.add_argument(
        "--existing",
        help="JSON of the user's current ratings (uri -> stars), e.g. from the "
        "library database; fill mode cannot see them through the API",
    )
    parser.add_argument(
        "--root",
        default="music",
        help="the folder the music library sits under, on both sides (default: music)",
    )
    parser.add_argument(
        "--out",
        default="ma-itunes-ratings-report",
        help="report directory (default: ma-itunes-ratings-report)",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="write the changes (without it the run only reports)",
    )
    parser.add_argument(
        "--limit", type=int, help="stop after this many requests (trial run)"
    )
    parser.add_argument(
        "--pace", type=float, default=0.0, help="seconds to wait after each request"
    )
    parser.add_argument(
        "--state", help="checkpoint file, so an interrupted apply run can resume"
    )
    return parser


def load_existing_ratings(path: str) -> dict[str, float]:
    """Read the user's current rating by uri from a JSON file.

    Accepts either ``{"library://track/1": 4.0}`` or a list of
    ``{"uri": "...", "rating": 4.0}`` rows; entries without a rating are skipped.
    """
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    if isinstance(data, dict):
        return {uri: float(stars) for uri, stars in data.items() if stars is not None}
    return {
        row["uri"]: float(row["rating"])
        for row in data
        if row.get("uri") and row.get("rating") is not None
    }


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line tool."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.ma_url or not args.token:
        parser.error("--ma-url and --token (or MA_URL and MA_TOKEN) are required")
    mode = Mode(args.mode)
    if args.apply and mode is Mode.REPORT:
        parser.error("--mode report never applies changes; use fill or overwrite")

    source = args.itunes_xml or args.itl_json
    print(f"reading iTunes ratings from {source}", flush=True)
    if args.itunes_xml:
        itunes_tracks: list[ItunesTrack] = read_itunes_xml(
            args.itunes_xml, include_computed=args.xml_include_computed
        )
    else:
        itunes_tracks = read_itl_json(args.itl_json)
    print(f"  {len(itunes_tracks)} rated tracks", flush=True)

    ma = MusicAssistant(args.ma_url, args.token)
    try:
        library = list(ma.iter_library_tracks())
    except MusicAssistantError as err:
        print(f"cannot read the Music Assistant library: {err}", file=sys.stderr)
        return 1
    print(f"  {len(library)} library tracks read", flush=True)

    existing = load_existing_ratings(args.existing) if args.existing else {}
    plan = build_plan(itunes_tracks, library, existing, mode=mode, root=args.root)
    files = write_report(args.out, plan)

    stats = plan.stats
    print(f"mode: {mode.value}")
    print(f"  matched: {stats['matched']}")
    print(f"  unmatched (no library path / not in library): "
          f"{stats['unmatched_no_key']} / {stats['unmatched_not_in_library']}")
    print(f"  already the same rating: {stats['already_same']}")
    print(f"  conflicts with an existing rating: {len(plan.conflicts)}")
    print(f"  changes planned: {len(plan.changes)} "
          f"(rate {stats['would_rate']}, clear {stats['would_clear']})")
    print(f"report: {files['report']}")
    print(f"conflicts: {files['conflicts']}")

    if not args.apply:
        print("dry run: pass --apply to write the changes")
        return 0
    counts = apply_plan(
        ma,
        plan,
        state_path=args.state,
        pace=args.pace,
        limit=args.limit,
    )
    print(
        f"applied {counts['applied']}, failed {counts['failed']}, "
        f"skipped (already applied) {counts['skipped']}"
    )
    return 0 if counts["failed"] == 0 else 1
