"""Engine-neutral transcript: every speech-to-text engine produces this shape.

Downstream code (take selection, captions, cuts) reads only these fields. `conf` may be
None, because not every engine reports a confidence, so nothing may depend on it.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Protocol

SCHEMA_VERSION = 1


@dataclass
class Word:
    id: str            # "w_0042", stable for the life of the transcript
    text: str
    start: float       # seconds in the source audio
    end: float
    conf: float | None
    segment: str       # "s_007"
    source: str | None = None   # raw file name when a project has several takes


@dataclass
class Segment:
    id: str
    start: float
    end: float
    text: str
    source: str | None = None


@dataclass
class Transcript:
    engine: str
    model: str
    language: str | None
    audio: str
    duration: float
    words: list[Word] = field(default_factory=list)
    segments: list[Segment] = field(default_factory=list)
    word_timestamps: str = "native"   # "native" | "aligned" | "none"
    meta: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"schema_version": SCHEMA_VERSION, **asdict(self)}

    def write(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return path

    @property
    def text(self) -> str:
        return " ".join(s.text.strip() for s in self.segments).strip()


def word_id(n: int) -> str:
    return f"w_{n:04d}"


def segment_id(n: int) -> str:
    return f"s_{n:03d}"


class Engine(Protocol):
    name: str
    model: str

    def load(self) -> None:
        """Load weights. Timed separately from transcription."""

    def transcribe(self, audio: Path, language: str | None) -> Transcript:
        ...

    def unload(self) -> None:
        """Free GPU memory before the next GPU step."""
