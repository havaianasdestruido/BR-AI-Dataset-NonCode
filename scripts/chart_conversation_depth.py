"""Generate graphs showing how deep (in rounds) conversations go."""

from __future__ import annotations

import argparse
import statistics
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib.pyplot as plt

from dataset_loader import DEFAULT_DATASET_DIR, DEFAULT_OUTPUT_DIR, load_conversations


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate charts of conversation depth (number of user rounds)."
    )
    parser.add_argument(
        "--dataset-dir",
        type=Path,
        default=DEFAULT_DATASET_DIR,
        help="Path to the dataset directory (default: dataset/).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Directory to write generated charts (default: output/).",
    )
    return parser.parse_args()


def plot_depth_distribution(round_counts: list[int], output_path: Path) -> None:
    counter = Counter(round_counts)
    rounds_sorted = sorted(counter.keys())
    counts = [counter[r] for r in rounds_sorted]
    total = len(round_counts)

    mean_val = statistics.mean(round_counts)
    median_val = statistics.median(round_counts)
    mode_val = counter.most_common(1)[0][0]

    fig, ax = plt.subplots(figsize=(10.5, 6))
    bars = ax.bar(
        [str(r) for r in rounds_sorted],
        counts,
        color="#7C3AED",
        edgecolor="none",
        width=0.72,
    )

    max_count = max(counts) if counts else 1
    for bar, count in zip(bars, counts):
        pct = count / total * 100.0
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            count + max_count * 0.015,
            f"{count:,}\n({pct:.1f}%)",
            ha="center",
            va="bottom",
            fontsize=8.5,
            color="#333333",
        )

    ax.set_ylim(0, max_count * 1.18)
    ax.set_title(
        f"Conversation Depth Distribution (Rounds per Conversation, n={total:,})",
        fontsize=13,
        fontweight="bold",
        pad=12,
    )
    ax.set_xlabel("Rounds (User Questions per Conversation)", fontsize=10)
    ax.set_ylabel("Number of Conversations", fontsize=10)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    stats_text = (
        f"Mean: {mean_val:.2f} rounds\n"
        f"Median: {median_val:.1f} rounds\n"
        f"Mode: {mode_val} rounds\n"
        f"Min–Max: {min(rounds_sorted)}–{max(rounds_sorted)}"
    )
    ax.text(
        0.98,
        0.95,
        stats_text,
        transform=ax.transAxes,
        ha="right",
        va="top",
        fontsize=9,
        bbox={"boxstyle": "round,pad=0.5", "facecolor": "#F5F3FF", "edgecolor": "#C4B5FD"},
    )

    plt.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=150)
    plt.close(fig)


def plot_depth_by_subject(subject_rounds: dict[str, list[int]], output_path: Path) -> None:
    rows = [
        (subject, statistics.mean(vals), len(vals))
        for subject, vals in subject_rounds.items()
        if vals
    ]
    rows.sort(key=lambda r: r[1])

    labels = [r[0] for r in rows]
    means = [r[1] for r in rows]
    counts = [r[2] for r in rows]

    fig_height = max(6.0, 0.38 * len(rows) + 1.8)
    fig, ax = plt.subplots(figsize=(11, fig_height))
    bars = ax.barh(labels, means, color="#9333EA", edgecolor="none")

    max_mean = max(means) if means else 1.0
    for bar, mean_val, n_items in zip(bars, means, counts):
        ax.text(
            mean_val + max_mean * 0.015,
            bar.get_y() + bar.get_height() / 2,
            f"{mean_val:.2f} (n={n_items:,})",
            va="center",
            ha="left",
            fontsize=8.5,
            color="#333333",
        )

    ax.set_xlim(0, max_mean * 1.24)
    ax.set_title(
        "Average Conversation Depth (Rounds) by Subject",
        fontsize=13,
        fontweight="bold",
        pad=12,
    )
    ax.set_xlabel("Average Rounds per Conversation", fontsize=10)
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

    round_counts: list[int] = []
    subject_rounds: dict[str, list[int]] = defaultdict(list)
    for rec in records:
        r = rec.rounds
        if r <= 0:
            continue
        round_counts.append(r)
        subject_rounds[rec.subject].append(r)

    if not round_counts:
        print("No valid conversations found.")
        return

    counter = Counter(round_counts)
    print(
        f"\nConversation depth summary ({len(round_counts):,} conversations):\n"
        f"  Mean:   {statistics.mean(round_counts):.2f} rounds\n"
        f"  Median: {statistics.median(round_counts):.1f} rounds\n"
        f"  Min:    {min(round_counts)} rounds\n"
        f"  Max:    {max(round_counts)} rounds\n"
        f"  Distribution:"
    )
    for r in sorted(counter):
        cnt = counter[r]
        print(f"    {r:>2} rounds: {cnt:>6,} ({cnt / len(round_counts) * 100:5.2f}%)")

    dist_path = args.output_dir / "conversation_depth_distribution.png"
    subj_path = args.output_dir / "conversation_depth_by_subject.png"
    plot_depth_distribution(round_counts, dist_path)
    plot_depth_by_subject(subject_rounds, subj_path)

    print(f"\nSaved depth distribution chart to {dist_path}")
    print(f"Saved depth by subject chart to {subj_path}")


if __name__ == "__main__":
    main()
