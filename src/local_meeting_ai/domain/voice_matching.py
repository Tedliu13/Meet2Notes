"""Per-call voice matching diagnostics, retained with the job rather than global state."""

from typing import Any


class SpeakerMatches(dict[int, Any]):
    def __init__(self, matches: dict[int, Any], diagnostics: dict[str, Any]) -> None:
        super().__init__(matches)
        self.diagnostics = diagnostics
