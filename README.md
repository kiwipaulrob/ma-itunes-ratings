# ma-itunes-ratings

Import song star ratings from an iTunes library into **Music Assistant**.

iTunes keeps a song's star rating in its library database (the `.itl`), not in
the audio file. Music Assistant reads ratings from file tags but has no way to
see the iTunes library, so all those stars stay behind. This tool reads the
iTunes ratings and writes them to Music Assistant as each user's own star
ratings (the same 0.5–5.0 stars the star picker sets).

It is a small stand-alone command line tool, built so the same modules can be
wrapped as a Music Assistant community provider later (see
[Toward a community provider](#toward-a-community-provider)).

## How existing ratings are treated

Three modes, chosen with `--mode`:

| Mode | What it does | When to use |
| --- | --- | --- |
| `fill` (default) | Rates only tracks you have **no** star rating for in Music Assistant. Tracks you already rated differently are listed as conflicts and left alone. | The safe default: your recent ratings in Music Assistant always win, iTunes fills in the rest. |
| `overwrite` | iTunes wins: every matched track gets the iTunes rating, and ratings you hold in Music Assistant for tracks iTunes has unrated are **cleared**. | A clean start from the iTunes library. |
| `report` | Changes nothing. Writes the same report, conflicts and counts a real run would. | Review before deciding (also the default when `--apply` is left off). |

Nothing is ever written without `--apply`: a run without it is always a dry
run that writes `report.json` and `conflicts.csv` into `--out` (default
`./ma-itunes-ratings-report`).

Useful before any `--apply` run: snapshot Music Assistant's ratings (they live
in the `favorites` table of `library.db`), and use `--state` so an interrupted
run resumes where it stopped.

## Getting the iTunes ratings out

Two sources are supported:

**An `.itl` library database** (the current library, no export needed). The
binary format needs a parser: `tools/extract_itl.py` uses
[musicdb_parser](https://github.com/nova77/musicdb_parser) (MIT):

```bash
git clone https://github.com/nova77/musicdb_parser /opt/musicdb_parser
pip install cryptography
PYTHONPATH=/opt/musicdb_parser python3 tools/extract_itl.py \
    "/path/to/iTunes Library.itl" itl-tracks.json
```

**An `iTunes Music Library.xml` export** (File → Library → Export Library...):

```bash
ma-itunes-ratings --itunes-xml "iTunes Music Library.xml" ...
```

iTunes' XML also carries *computed* ratings, which iTunes read from the audio
file's own tags; Music Assistant imports those itself. They are skipped unless
you pass `--xml-include-computed`.

## Usage

```bash
export MA_URL=http://192.168.214.159:8095
export MA_TOKEN=...            # a Music Assistant API token with library write access

# report only (dry run)
ma-itunes-ratings --itl-json itl-tracks.json --mode fill

# apply it
ma-itunes-ratings --itl-json itl-tracks.json --mode fill --apply --state run.state.json

# rate a few first, to check the result in the UI
ma-itunes-ratings --itl-json itl-tracks.json --mode fill --apply --limit 20
```

Options worth knowing:

- `--existing FILE` — JSON of the ratings you already hold in Music Assistant
  (`{"library://track/1": 4.0}` or `[{"uri": ..., "rating": ...}]`). The
  library *listing* API does not carry ratings, so `fill` needs this file to
  see them; without it every matched track is treated as unrated. (In `fill`
  mode an already-agreed rating will just be written again as the same value.)
- `--root music` — the folder the music library sits under, on both sides
  (default `music`).
- `--limit N`, `--pace SECONDS` — trial runs and throttling.
- `--state FILE` — checkpoint of applied uris; re-run with the same file to
  resume.

## How tracks are matched

iTunes stores a Windows path (`P:\music\Artist\Album\01 Track.mp3` or its
`file://localhost/P:/music/...` URL form, in an XML export). Music Assistant's
filesystem provider ids are relative paths (`pdrive/music/Artist/Album/...` or
`music/Artist/Album/...`). Both reduce to the part below the library root
(`music/artist/album/01 track.mp3`) and are compared case-insensitively. A
track with no filesystem provider mapping (a streaming-only item) cannot be
matched and is counted as unmatched.

Ratings are written with the `music/ratings/set_item` API command against the
library track's `library://track/<id>` uri, so only tracks that exist in the
Music Assistant library are rated.

## Duplicates and missing tracks

**Duplicate iTunes entries.** iTunes can carry the same recording more than
once, in two shapes:

- the same location listed twice in the `.itl`;
- two files of the same song in different folders (e.g. the album copy and a
  compilation copy), which Music Assistant has merged into **one library
  track** with several file mappings — both paths normalise to that track's
  uri.

Either way the pair collapses to one rating call: the extra entry is counted
under `duplicate` in the report and **the higher star rating wins** (a 4-star
album copy plus a 1-star compilation copy leaves the track on 4 stars). A
track is never rated twice.

**Duplicate paths on the Music Assistant side.** The path index maps each
normalised path to one library track. A track listed through both of its
filesystem provider mappings (`filesystem_local` `pdrive/music/...` and
`filesystem_smb` `music/...`) normalises to the same key, so it is one track
and gets one rating call. If two separate library tracks share a path, the
first one wins and the other is left unrated.

**Missing and unmatched tracks** are counted, never guessed at — there is no
fuzzy title/artist matching:

- `unmatched_no_key` — the iTunes location has no local library path to match
  on. In practice these are `https://` locations (streamed podcast episodes
  and similar); nothing is written.
- `unmatched_not_in_library` — the location has the library root (`--root`,
  default `music`) but no Music Assistant library track has that path: a file
  outside the track library (podcast folders, videos), a moved or renamed
  file, or one missing from the media share. Nothing is written: rating a
  non-library item would add it to the library, which this tool never does.

Both counters, plus `duplicate`, are in the report's `stats`
(`report.json`).

## Limits

- A rating is written to the API user the token belongs to (per-user state).
- Unmatched iTunes tracks (moved, missing, renamed files) are reported, not
  guessed; there is no fuzzy title/artist matching.
- Provider playlists, streaming tracks and podcasts are out of scope.

## Toward a community provider

The pieces are deliberately separated so a Music Assistant community provider
can wrap them without rework:

- `itunes.py` — read the ratings (`.itl` JSON or XML export) into plain data.
- `paths.py` — compare iTunes and Music Assistant paths.
- `ratings.py` — iTunes 0–100 to Music Assistant stars.
- `plan.py` — match, and decide the changes for a mode (pure functions).
- `apply.py` / `ma.py` — write a plan through the API.
- `report.py` — report files.

A provider would replace `ma.py`'s HTTP calls with the server's own library
calls and `apply.py`'s loop with the server's rating API, keeping the rest.

## Development

```bash
pip install -e .[test]
pytest
```

## Licence

MIT — see [LICENSE](LICENSE).
