"""Detect repeated synthetic/boilerplate assistant messages and closing phrases."""

from __future__ import annotations

import argparse
import csv
import re
from collections import Counter
from pathlib import Path

from dataset_loader import DEFAULT_DATASET_DIR, DEFAULT_OUTPUT_DIR, load_conversations

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Find repeated boilerplate assistant messages and trailing sentences."
    )
    parser.add_argument(
        "--dataset-dir",
        type=Path,
        default=DEFAULT_DATASET_DIR,
        help="Path to the dataset directory (default: dataset/).",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=15,
        help="Number of top repeated items to display per category (default: 15).",
    )
    parser.add_argument(
        "--min-count",
        type=int,
        default=5,
        help="Minimum occurrences to include in the CSV report (default: 5).",
    )
    parser.add_argument(
        "--output-csv",
        type=Path,
        default=DEFAULT_OUTPUT_DIR / "template_phrases.csv",
        help="Path to save the CSV report (default: output/template_phrases.csv).",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    records, stats = load_conversations(args.dataset_dir)
    print(
        f"Loaded {stats.records_loaded:,} conversations from {stats.files_read} files "
        f"(skipped {stats.skipped_lines} non-record lines)."
    )

    full_assistant_counts: Counter[str] = Counter()
    last_sentence_counts: Counter[str] = Counter()
    total_assistant_msgs = 0

    for rec in records:
        for msg in rec.assistant_messages:
            text = msg.strip()
            if not text:
                continue
            total_assistant_msgs += 1
            full_assistant_counts[text] += 1
            parts = _SENTENCE_SPLIT_RE.split(text)
            if parts:
                last_sentence = parts[-1].strip()
                if len(last_sentence) >= 20:
                    last_sentence_counts[last_sentence] += 1

    print(f"\nTotal assistant messages: {total_assistant_msgs:,}")
    print(f"Unique exact assistant messages: {len(full_assistant_counts):,}")

    print(f"\nTop {args.top} repeated exact assistant messages:")
    for rank, (text, count) in enumerate(full_assistant_counts.most_common(args.top), start=1):
        pct = count / total_assistant_msgs * 100.0
        print(f"  {rank:>2}. {count:>5,} ({pct:4.2f}%)  {text[:100]}")

    print(f"\nTop {args.top} repeated closing sentences:")
    for rank, (text, count) in enumerate(last_sentence_counts.most_common(args.top), start=1):
        pct = count / total_assistant_msgs * 100.0
        print(f"  {rank:>2}. {count:>5,} ({pct:4.2f}%)  {text[:100]}")

    args.output_csv.parent.mkdir(parents=True, exist_ok=True)
    with args.output_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["category", "count", "pct_of_assistant_messages", "text"])
        for text, count in full_assistant_counts.most_common():
            if count < args.min_count:
                break
            writer.writerow(
                ["full_message", count, f"{count / total_assistant_msgs * 100:.4f}", text]
            )
        for text, count in last_sentence_counts.most_common():
            if count < args.min_count:
                break
            writer.writerow(
                ["closing_sentence", count, f"{count / total_assistant_msgs * 100:.4f}", text]
            )
    print(f"\nSaved template phrases report to {args.output_csv}")


if __name__ == "__main__":
    main()
