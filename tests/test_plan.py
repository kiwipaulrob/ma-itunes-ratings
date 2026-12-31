import json

from ma_itunes_ratings.itunes import ItunesTrack, read_itl_json
from ma_itunes_ratings.ma import LibraryTrack
from ma_itunes_ratings.plan import Mode, build_plan

LIBRARY = [
    LibraryTrack("library://track/1", "A", ("pdrive/music/Artist/Album/01 A.mp3",)),
    LibraryTrack("library://track/2", "B", ("pdrive/music/Artist/Album/02 B.mp3",)),
    LibraryTrack("library://track/3", "C", ("music/Artist/Album/03 C.mp3",)),
]
ITUNES = [
    ItunesTrack("P:\\music\\Artist\\Album\\01 A.mp3", 80),
    ItunesTrack("P:\\music\\Artist\\Album\\02 B.mp3", 60),
    ItunesTrack("P:\\music\\Artist\\Album\\09 Missing.mp3", 100),
]


def test_fill_rates_unrated_and_reports_conflicts():
    plan = build_plan(ITUNES, LIBRARY, {"library://track/2": 2.0}, Mode.FILL)

    assert [(c.uri, c.stars) for c in plan.changes] == [("library://track/1", 4.0)]
    assert [(c.uri, c.ma_stars, c.itunes_stars) for c in plan.conflicts] == [
        ("library://track/2", 2.0, 3.0)
    ]
    assert plan.stats["matched"] == 2
    assert plan.stats["unmatched_not_in_library"] == 1
    assert plan.stats["would_rate"] == 1


def test_fill_skips_a_rating_that_already_agrees():
    existing = {"library://track/1": 4.0, "library://track/2": 3.0}
    plan = build_plan(ITUNES, LIBRARY, existing, Mode.FILL)

    assert plan.stats["already_same"] == 2
    assert plan.conflicts == []
    assert [c.uri for c in plan.changes] == []


def test_overwrite_replaces_and_clears():
    existing = {"library://track/2": 2.0, "library://track/3": 5.0}
    plan = build_plan(ITUNES, LIBRARY, existing, Mode.OVERWRITE)

    changes = {(c.uri, c.stars) for c in plan.changes}
    assert changes == {
        ("library://track/1", 4.0),
        ("library://track/2", 3.0),
        ("library://track/3", None),
    }
    assert plan.stats["would_clear"] == 1


def test_report_changes_nothing_but_counts():
    plan = build_plan(ITUNES, LIBRARY, {"library://track/2": 2.0}, Mode.REPORT)

    assert plan.changes == []
    assert len(plan.conflicts) == 1
    assert plan.stats["would_rate"] == 1


def test_unmatched_location_without_the_root_is_counted():
    tracks = [ItunesTrack("D:\\elsewhere\\x.mp3", 100)]
    plan = build_plan(tracks, LIBRARY, None, Mode.FILL)

    assert plan.stats["unmatched_no_key"] == 1
    assert plan.changes == []


def test_itl_json_reader_keeps_only_rated_located_tracks(tmp_path):
    path = tmp_path / "itl.json"
    path.write_text(
        json.dumps(
            {
                "tracks": [
                    {"location": "P:\\music\\a.mp3", "rating": 80},
                    {"location": "P:\\music\\b.mp3", "rating": 0},
                    {"rating": 60},
                ]
            }
        )
    )

    tracks = read_itl_json(str(path))

    assert tracks == [ItunesTrack("P:\\music\\a.mp3", 80)]
