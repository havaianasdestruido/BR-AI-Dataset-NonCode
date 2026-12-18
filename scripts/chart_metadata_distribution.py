"""Generate distribution charts for dataset metadata (subject, level, grade, type)."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

import matplotlib.pyplot as plt

from chart_question_starts import plot_horizontal_bars
from dataset_loader import DEFAULT_DATASET_DIR, DEFAULT_OUTPUT_DIR, load_conversations


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate charts of subject, educational level/grade, and conversation type."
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
        help="Directory to save generated charts (default: output/).",
    )
    return parser.parse_args()


def plot_level_and_grade(
    levels: Counter[str],
    grades: Counter[str],
    total: int,
    output_path: Path,
) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 6))

    # Left panel: Educational level
    lvl_items = levels.most_common()
    lvl_labels = [k for k, _ in reversed(lvl_items)]
    lvl_counts = [v for _, v in reversed(lvl_items)]
    bars1 = ax1.barh(lvl_labels, lvl_counts, color="#0284C7", edgecolor="none")
    max1 = max(lvl_counts) if lvl_counts else 1
    for bar, count in zip(bars1, lvl_counts):
        ax1.text(
            count + max1 * 0.015,
            bar.get_y() + bar.get_height() / 2,
            f"{count:,} ({count / total * 100:.1f}%)",
            va="center",
            ha="left",
            fontsize=8.5,
        )
    ax1.set_xlim(0, max1 * 1.28)
    ax1.set_title("Educational Level", fontsize=12, fontweight="bold")
    ax1.set_xlabel("Conversations")
    ax1.grid(axis="x", linestyle="--", alpha=0.4)
    ax1.set_axisbelow(True)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Right panel: Grade
    grd_items = grades.most_common(15)
    grd_labels = [k for k, _ in reversed(grd_items)]
    grd_counts = [v for _, v in reversed(grd_items)]
    bars2 = ax2.barh(grd_labels, grd_counts, color="#0D9488", edgecolor="none")
    max2 = max(grd_counts) if grd_counts else 1
    for bar, count in zip(bars2, grd_counts):
        ax2.text(
            count + max2 * 0.015,
            bar.get_y() + bar.get_height() / 2,
            f"{count:,} ({count / total * 100:.1f}%)",
            va="center",
            ha="left",
            fontsize=8.5,
        )
    ax2.set_xlim(0, max2 * 1.28)
    ax2.set_title("Grade (Top 15)", fontsize=12, fontweight="bold")
    ax2.set_xlabel("Conversations")
    ax2.grid(axis="x", linestyle="--", alpha=0.4)
    ax2.set_axisbelow(True)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    fig.suptitle(
        f"Conversations by Educational Level and Grade (n={total:,})",
        fontsize=14,
        fontweight="bold",
        y=0.98,
    )
    plt.tight_layout(rect=(0, 0, 1, 0.94))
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

    subjects: Counter[str] = Counter()
    levels: Counter[str] = Counter()
    grades: Counter[str] = Counter()
    conv_types: Counter[str] = Counter()

    for rec in records:
        subjects[rec.subject] += 1
        lvl = rec.metadata.get("educational_level")
        levels[str(lvl).strip() if lvl else "Unknown"] += 1
        grd = rec.metadata.get("grade")
        grades[str(grd).strip() if grd else "None / N/A"] += 1
        ctype = rec.metadata.get("conversation_type")
        conv_types[str(ctype).strip() if ctype else "Unknown"] += 1

    total = len(records)
    print(f"\nUnique subjects: {len(subjects)}")
    for k, v in subjects.most_common(10):
        print(f"  - {k}: {v:,} ({v / total * 100:.1f}%)")

    subj_path = args.output_dir / "subject_distribution.png"
    level_path = args.output_dir / "educational_level_grade.png"
    type_path = args.output_dir / "conversation_type_distribution.png"

    plot_horizontal_bars(
        items=subjects.most_common(25),
        total=total,
        title=f"Conversations by Subject (Top 25, n={total:,})",
        xlabel="Conversations",
        color="#2563EB",
        output_path=subj_path,
    )
    plot_level_and_grade(levels, grades, total, level_path)
    plot_horizontal_bars(
        items=conv_types.most_common(20),
        total=total,
        title=f"Conversations by Type (n={total:,})",
        xlabel="Conversations",
        color="#D97706",
        output_path=type_path,
    )

    print(f"\nSaved subject chart to {subj_path}")
    print(f"Saved level/grade chart to {level_path}")
    print(f"Saved conversation type chart to {type_path}")


if __name__ == "__main__":
    main()
