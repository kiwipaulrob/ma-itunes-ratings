"""Path keys that let an iTunes library location find its Music Assistant track."""

from urllib.parse import unquote


def normalize_path(value: str) -> str:
    """A path as a comparable string: forward slashes, lowercase, no URL wrapper."""
    value = value.strip()
    lower = value.lower()
    if lower.startswith("file://localhost/"):
        value = value[len("file://localhost/"):]
    elif lower.startswith("file:///"):
        value = value[len("file:///"):]
    value = unquote(value).replace("\\", "/").lower()
    while "//" in value:
        value = value.replace("//", "/")
    return value


def strip_drive(path: str) -> str:
    """Drop a Windows drive prefix ('p:/music/...' -> 'music/...')."""
    if len(path) > 2 and path[1] == ":" and path[2] == "/":
        return path[3:]
    return path.lstrip("/")


def library_key(value: str, root: str = "music") -> str | None:
    """The part of a path below the library root, lowercase, for matching.

    iTunes locations are Windows paths (``P:\\music\\Artist\\...``) and Music
    Assistant filesystem provider item ids are relative paths
    (``pdrive/music/Artist/...`` or ``music/Artist/...``). Both reduce to
    ``music/artist/...`` once the drive or share in front of the root is
    dropped. Returns None for a path that does not contain the root.
    """
    path = strip_drive(normalize_path(value))
    root = root.strip("/").lower()
    if path == root or path.startswith(root + "/"):
        return path
    marker = "/" + root + "/"
    index = path.find(marker)
    if index >= 0:
        return path[index + 1:]
    return None
