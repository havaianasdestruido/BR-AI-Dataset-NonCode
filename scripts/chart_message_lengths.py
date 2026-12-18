"""Analyze and chart user vs. assistant message lengths across the dataset."""

from __future__ import annotations

import argparse
import statistics
from pathlib import Path

import matplotlib.pyplot as plt

from dataset_loader import DEFAULT_DATASET_DIR, DEFAULT_OUTPUT_DIR, load_conversations


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate histograms comparing user and assistant message lengths."
    )
    parser.add_argument(
        "--dataset-dir",
        type=Path,
        default=DEFAULT_DATASET_DIR,
        help="Path to the dataset directory (default: dataset/).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_DIR / "message_lengths.png",
        help="Output chart image path (default: output/message_lengths.png).",
    )
    return parser.parse_args()


def _percentile(sorted_vals: list[int], pct: float) -> int:
    if not sorted_vals:
        return 0
    idx = min(len(sorted_vals) - 1, max(0, int(round((len(sorted_vals) - 1) * pct))))
    return sorted_vals[idx]


def _summary_line(label: str, values: list[int], unit: str) -> str:
    s = sorted(values)
    return (
        f"  {label:<10} mean={statistics.mean(s):6.1f}  "
        f"p50={_percentile(s, 0.50):>4}  p90={_percentile(s, 0.90):>4}  "
        f"p99={_percentile(s, 0.99):>4}  max={s[-1]:>5} {unit}"
    )


def main() -> None:
    args = parse_args()
    records, stats = load_conversations(args.dataset_dir)
    print(
        f"Loaded {stats.records_loaded:,} conversations from {stats.files_read} files "
        f"(skipped {stats.skipped_lines} non-record lines)."
    )

    user_words: list[int] = []
    assistant_words: list[int] = []
    user_chars: list[int] = []
    assistant_chars: list[int] = []

    for rec in records:
        for msg in rec.user_messages:
            user_words.append(len(msg.split()))
            user_chars.append(len(msg))
        for msg in rec.assistant_messages:
            assistant_words.append(len(msg.split()))
            assistant_chars.append(len(msg))

    print(f"\nWord length summary ({len(user_words):,} user, {len(assistant_words):,} assistant):")
    print(_summary_line("User", user_words, "words"))
    print(_summary_line("Assistant", assistant_words, "words"))
    print("\nCharacter length summary:")
    print(_summary_line("User", user_chars, "chars"))
    print(_summary_line("Assistant", assistant_chars, "chars"))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.5))

    # Clip histograms at the 99th percentile so outliers don't flatten the chart.
    w_cap = max(_percentile(sorted(user_words), 0.99), _percentile(sorted(assistant_words), 0.99))
    c_cap = max(_percentile(sorted(user_chars), 0.99), _percentile(sorted(assistant_chars), 0.99))

    ax1.hist(
        [v for v in user_words if v <= w_cap],
        bins=40,
        alpha=0.65,
        color="#2563EB",
        label=f"User (median={statistics.median(user_words):.0f})",
    )
    ax1.hist(
        [v for v in assistant_words if v <= w_cap],
        bins=40,
        alpha=0.65,
        color="#059669",
        label=f"Assistant (median={statistics.median(assistant_words):.0f})",
    )
    ax1.set_title("Message Length in Words (≤ p99)", fontsize=12, fontweight="bold")
    ax1.set_xlabel("Words per message")
    ax1.set_ylabel("Messages")
    ax1.legend()
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    ax2.hist(
        [v for v in user_chars if v <= c_cap],
        bins=40,
        alpha=0.65,
        color="#2563EB",
        label=f"User (median={statistics.median(user_chars):.0f})",
    )
    ax2.hist(
        [v for v in assistant_chars if v <= c_cap],
        bins=40,
        alpha=0.65,
        color="#059669",
        label=f"Assistant (median={statistics.median(assistant_chars):.0f})",
    )
    ax2.set_title("Message Length in Characters (≤ p99)", fontsize=12, fontweight="bold")
    ax2.set_xlabel("Characters per message")
    ax2.set_ylabel("Messages")
    ax2.legend()
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    fig.suptitle(
        "User vs. Assistant Message Length Distributions",
        fontsize=14,
        fontweight="bold",
        y=0.98,
    )
    plt.tight_layout(rect=(0, 0, 1, 0.93))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=150)
    plt.close(fig)
    print(f"\nSaved message length chart to {args.output}")


if __name__ == "__main__":
    main()
