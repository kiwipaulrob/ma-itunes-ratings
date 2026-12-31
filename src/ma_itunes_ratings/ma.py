"""A small Music Assistant API client: list library tracks, set star ratings."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

#: Provider domains whose item ids are file paths inside the music library.
FILE_PROVIDER_DOMAINS = frozenset({"filesystem_local", "filesystem_smb"})


class MusicAssistantError(RuntimeError):
    """Raised when the Music Assistant API refuses a command or cannot be reached."""


@dataclass(frozen=True)
class LibraryTrack:
    """A library track, with the file paths its provider mappings carry."""

    uri: str
    name: str
    paths: tuple[str, ...]


class MusicAssistant:
    """The slice of the Music Assistant API this import needs."""

    def __init__(
        self,
        url: str,
        token: str,
        timeout: float = 60.0,
        retries: int = 3,
    ) -> None:
        url = url.rstrip("/")
        if not url.endswith("/api"):
            url += "/api"
        self.url = url
        self.token = token
        self.timeout = timeout
        self.retries = retries

    def call(self, command: str, args: dict | None = None) -> object:
        """Run one API command and return its result."""
        payload = json.dumps(
            {"message_id": "ma-itunes-ratings", "command": command, "args": args or {}}
        ).encode()
        request = urllib.request.Request(
            self.url,
            data=payload,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
            },
        )
        body: object = None
        for attempt in range(1, self.retries + 1):
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    body = json.loads(response.read().decode())
                break
            except urllib.error.HTTPError as err:
                detail = err.read().decode(errors="replace")[:300]
                if attempt == self.retries or err.code in (400, 401, 403):
                    raise MusicAssistantError(f"{command} failed ({err.code}): {detail}") from err
            except (urllib.error.URLError, TimeoutError, OSError) as err:
                if attempt == self.retries:
                    raise MusicAssistantError(f"{command} failed: {err}") from err
            time.sleep(2**attempt)
        if isinstance(body, dict) and body.get("error_code"):
            raise MusicAssistantError(
                f"{command} failed: {body.get('details') or body}"
            )
        return body

    def iter_library_tracks(self, page_size: int = 1000):
        """Yield every library track, paging the library listing."""
        offset = 0
        while True:
            page = self.call(
                "music/tracks/library_items", {"limit": page_size, "offset": offset}
            )
            if not isinstance(page, list) or not page:
                return
            for item in page:
                yield LibraryTrack(
                    uri=item["uri"],
                    name=item.get("name", ""),
                    paths=self._file_paths(item),
                )
            if len(page) < page_size:
                return
            offset += page_size

    @staticmethod
    def _file_paths(item: dict) -> tuple[str, ...]:
        paths = []
        for mapping in item.get("provider_mappings") or []:
            if mapping.get("provider_domain") not in FILE_PROVIDER_DOMAINS:
                continue
            item_id = mapping.get("item_id")
            if item_id:
                paths.append(item_id)
        return tuple(paths)

    def set_rating(self, uri: str, rating: float | None) -> None:
        """Set the signed-in user's star rating on a library item (None clears it)."""
        self.call("music/ratings/set_item", {"item": uri, "rating": rating})
