"""Shared loader and text utilities for the BR-AI-Dataset-NonCode JSONL files."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

DEFAULT_DATASET_DIR = Path(__file__).resolve().parent.parent / "dataset"
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output"

_WHITESPACE_RE = re.compile(r"\s+")
_PUNCT_STRIP_RE = re.compile(r"[^\w\sÀ-ÖØ-öø-ÿ]", re.UNICODE)
_NATURAL_KEY_RE = re.compile(r"(\d+)")


@dataclass(frozen=True)
class ConversationRecord:
    """Single conversation parsed from a dataset JSONL line."""

    source_file: str
    line_number: int
    messages: tuple[dict[str, str], ...]
    metadata: dict[str, object]

    @property
    def user_messages(self) -> list[str]:
        return [
            m["content"].strip()
            for m in self.messages
            if m.get("role") == "user" and isinstance(m.get("content"), str)
        ]

    @property
    def assistant_messages(self) -> list[str]:
        return [
            m["content"].strip()
            for m in self.messages
            if m.get("role") == "assistant" and isinstance(m.get("content"), str)
        ]

    @property
    def rounds(self) -> int:
        """Number of user-initiated rounds in the conversation."""
        return len(self.user_messages)

    @property
    def turn_count(self) -> int:
        meta_count = self.metadata.get("turn_count")
        if isinstance(meta_count, int):
            return meta_count
        return len(self.messages)

    @property
    def subject(self) -> str:
        val = self.metadata.get("subject")
        return str(val).strip() if val else "Unknown"


@dataclass
class LoadStats:
    """Summary of files and lines read during dataset loading."""

    files_read: int = 0
    records_loaded: int = 0
    skipped_lines: int = 0
    skipped_details: list[tuple[str, int, str]] | None = None

    def __post_init__(self) -> None:
        if self.skipped_details is None:
            self.skipped_details = []


def _natural_sort_key(path: Path) -> list[int | str]:
    parts = _NATURAL_KEY_RE.split(path.name.lower())
    return [int(p) if p.isdigit() else p for p in parts]


def list_dataset_files(dataset_dir: Path = DEFAULT_DATASET_DIR) -> list[Path]:
    """Return all .json and .jsonl files inside dataset_dir in natural order."""
    files = [
        p
        for p in dataset_dir.iterdir()
        if p.is_file() and p.suffix.lower() in {".json", ".jsonl"}
    ]
    return sorted(files, key=_natural_sort_key)


def iter_conversations(
    dataset_dir: Path = DEFAULT_DATASET_DIR,
    stats: LoadStats | None = None,
) -> Iterator[ConversationRecord]:
    """Yield ConversationRecord objects from all JSON/JSONL files in dataset_dir."""
    files = list_dataset_files(dataset_dir)
    if stats is not None:
        stats.files_read = len(files)

    for path in files:
        raw_text = path.read_text(encoding="utf-8-sig")
        for line_number, raw_line in enumerate(raw_text.splitlines(), start=1):
            line = raw_line.strip()
            if not line:
                continue
            # Skip markdown code fences found in a few .jsonl files.
            if line.startswith("```"):
                if stats is not None:
                    stats.skipped_lines += 1
                    stats.skipped_details.append((path.name, line_number, "markdown fence"))
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError as exc:
                if stats is not None:
                    stats.skipped_lines += 1
                    stats.skipped_details.append((path.name, line_number, str(exc)))
                continue

            messages = payload.get("messages")
            if not isinstance(messages, list):
                if stats is not None:
                    stats.skipped_lines += 1
                    stats.skipped_details.append((path.name, line_number, "missing messages list"))
                continue

            metadata = payload.get("metadata")
            if not isinstance(metadata, dict):
                metadata = {}

            if stats is not None:
                stats.records_loaded += 1

            yield ConversationRecord(
                source_file=path.name,
                line_number=line_number,
                messages=tuple(m for m in messages if isinstance(m, dict)),
                metadata=metadata,
            )


def load_conversations(
    dataset_dir: Path = DEFAULT_DATASET_DIR,
) -> tuple[list[ConversationRecord], LoadStats]:
    """Load all valid conversations into memory along with loading statistics."""
    stats = LoadStats()
    records = list(iter_conversations(dataset_dir, stats=stats))
    return records, stats


def normalize_text(text: str) -> str:
    """Lowercase, strip punctuation/quotes, and collapse whitespace."""
    cleaned = _PUNCT_STRIP_RE.sub(" ", text.lower())
    return _WHITESPACE_RE.sub(" ", cleaned).strip()


def extract_start(text: str, num_words: int = 4) -> str:
    """Return the normalized first `num_words` words of a message."""
    words = normalize_text(text).split()
    if not words:
        return ""
    return " ".join(words[:num_words])
