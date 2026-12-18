"""Generate a bar chart of the most frequently used assistant answer starts."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from chart_question_starts import plot_horizontal_bars
from dataset_loader import (
    DEFAULT_DATASET_DIR,
    DEFAULT_OUTPUT_DIR,
    extract_start,
    load_conversations,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate a chart of the most used answer starts."
    )
    parser.add_argument(
        "--dataset-dir",
        type=Path,
        default=DEFAULT_DATASET_DIR,
        help="Path to the dataset directory (default: dataset/).",
    )
    parser.add_argument(
        "--words",
        type=int,
        default=4,
        help="Number of leading words to group by (default: 4).",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=20,
        help="Number of top answer starts to plot (default: 20).",
    )
    parser.add_argument(
        "--scope",
        choices=("first", "all"),
        default="first",
        help="Count only each conversation's first answer or all assistant answers.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_DIR / "answer_starts.png",
        help="Output chart image path (default: output/answer_starts.png).",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    records, stats = load_conversations(args.dataset_dir)
    print(
        f"Loaded {stats.records_loaded:,} conversations from {stats.files_read} files "
        f"(skipped {stats.skipped_lines} non-record lines)."
    )

    counter: Counter[str] = Counter()
    total = 0
    for rec in records:
        assistant_msgs = rec.assistant_messages
        if not assistant_msgs:
            continue
        selected = assistant_msgs[:1] if args.scope == "first" else assistant_msgs
        for msg in selected:
            start = extract_start(msg, num_words=args.words)
            if start:
                counter[start] += 1
                total += 1

    top_items = counter.most_common(args.top)
    if not top_items:
        print("No answers found.")
        return

    print(f"\nTop {len(top_items)} answer starts (first {args.words} words, scope={args.scope}):")
    for rank, (start, count) in enumerate(top_items, start=1):
        print(f"  {rank:>2}. {count:>5,} ({count / total * 100:5.2f}%)  {start}")

    scope_label = "Opening Answers" if args.scope == "first" else "All Assistant Answers"
    plot_horizontal_bars(
        items=top_items,
        total=total,
        title=f"Top {len(top_items)} Most Used Answer Starts — First {args.words} Words ({scope_label}, n={total:,})",
        xlabel="Frequency",
        color="#059669",
        output_path=args.output,
    )
    print(f"\nSaved chart to {args.output}")


if __name__ == "__main__":
    main()
