"""Generate a bar chart of the most frequently used question starts."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

import matplotlib.pyplot as plt

from dataset_loader import (
    DEFAULT_DATASET_DIR,
    DEFAULT_OUTPUT_DIR,
    extract_start,
    load_conversations,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate a chart of the most used question starts."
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
        help="Number of top question starts to plot (default: 20).",
    )
    parser.add_argument(
        "--scope",
        choices=("first", "all"),
        default="first",
        help="Count only each conversation's opening question or all user questions.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_DIR / "question_starts.png",
        help="Output chart image path (default: output/question_starts.png).",
    )
    return parser.parse_args()


def plot_horizontal_bars(
    items: list[tuple[str, int]],
    total: int,
    title: str,
    xlabel: str,
    color: str,
    output_path: Path,
) -> None:
    labels = [label for label, _ in reversed(items)]
    counts = [count for _, count in reversed(items)]

    fig_height = max(6.0, 0.42 * len(items) + 1.8)
    fig, ax = plt.subplots(figsize=(11, fig_height))
    bars = ax.barh(labels, counts, color=color, edgecolor="none")

    max_count = max(counts) if counts else 1
    for bar, count in zip(bars, counts):
        pct = (count / total * 100.0) if total else 0.0
        ax.text(
            count + max_count * 0.012,
            bar.get_y() + bar.get_height() / 2,
            f"{count:,} ({pct:.1f}%)",
            va="center",
            ha="left",
            fontsize=9,
            color="#333333",
        )

    ax.set_xlim(0, max_count * 1.22)
    ax.set_title(title, fontsize=13, fontweight="bold", pad=12)
    ax.set_xlabel(xlabel, fontsize=10)
    ax.grid(axis="x", linestyle="--", alpha=0.4)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=150)
    plt.close(fig)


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
        user_msgs = rec.user_messages
        if not user_msgs:
            continue
        selected = user_msgs[:1] if args.scope == "first" else user_msgs
        for msg in selected:
            start = extract_start(msg, num_words=args.words)
            if start:
                counter[start] += 1
                total += 1

    top_items = counter.most_common(args.top)
    if not top_items:
        print("No questions found.")
        return

    print(f"\nTop {len(top_items)} question starts (first {args.words} words, scope={args.scope}):")
    for rank, (start, count) in enumerate(top_items, start=1):
        print(f"  {rank:>2}. {count:>5,} ({count / total * 100:5.2f}%)  {start}")

    scope_label = "Opening Questions" if args.scope == "first" else "All User Questions"
    plot_horizontal_bars(
        items=top_items,
        total=total,
        title=f"Top {len(top_items)} Most Used Question Starts — First {args.words} Words ({scope_label}, n={total:,})",
        xlabel="Frequency",
        color="#2563EB",
        output_path=args.output,
    )
    print(f"\nSaved chart to {args.output}")


if __name__ == "__main__":
    main()
