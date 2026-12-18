"""Find exact and near-duplicate (~90% similarity) questions in the dataset."""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path

from dataset_loader import (
    DEFAULT_DATASET_DIR,
    DEFAULT_OUTPUT_DIR,
    load_conversations,
    normalize_text,
)

try:
    from rapidfuzz.fuzz import ratio as _rf_ratio

    def similarity_ratio(a: str, b: str) -> float:
        return _rf_ratio(a, b) / 100.0

    _BACKEND = "rapidfuzz"
except ImportError:

    def similarity_ratio(a: str, b: str) -> float:
        return SequenceMatcher(None, a, b).ratio()

    _BACKEND = "difflib"


class UnionFind:
    """Disjoint-set structure for clustering duplicate question strings."""

    def __init__(self, n: int) -> None:
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def _candidate_keys(text: str, threshold: float) -> list[tuple[int, str]]:
    """Build pigeonhole block keys so pairs with similarity >= threshold share a key."""
    n = len(text)
    if n < 12:
        return [(0, text[:3])] if n >= 3 else [(0, text)]
    # Approximate max edit budget for ratio >= threshold.
    max_edits = max(1, int(n * (1.0 - threshold)))
    num_blocks = min(max_edits + 1, 8)
    block_size = max(1, n // num_blocks)
    return [(i, text[i * block_size : (i + 1) * block_size]) for i in range(num_blocks)]


def find_duplicate_groups(
    unique_norms: list[str],
    threshold: float,
    min_length: int = 8,
) -> tuple[list[list[int]], dict[tuple[int, int], float]]:
    """Cluster unique normalized strings with similarity >= threshold."""
    n = len(unique_norms)
    uf = UnionFind(n)
    pair_scores: dict[tuple[int, int], float] = {}

    # Bucket strings by length so we only compare compatible lengths.
    index: dict[tuple[int, int, str], list[int]] = defaultdict(list)

    for idx, norm in enumerate(unique_norms):
        length = len(norm)
        if length < min_length:
            continue
        length_bucket = length // 4
        seen_candidates: set[int] = set()
        for key in _candidate_keys(norm, threshold):
            for delta in (-1, 0, 1):
                for other_idx in index.get((length_bucket + delta, key[0], key[1]), ()):
                    if other_idx in seen_candidates:
                        continue
                    seen_candidates.add(other_idx)
                    other = unique_norms[other_idx]
                    min_l = min(length, len(other))
                    max_l = max(length, len(other))
                    if (2.0 * min_l) / (min_l + max_l) < threshold:
                        continue
                    score = similarity_ratio(norm, other)
                    if score >= threshold:
                        uf.union(idx, other_idx)
                        pair_scores[(min(idx, other_idx), max(idx, other_idx))] = score
        for key in _candidate_keys(norm, threshold):
            index[(length_bucket, key[0], key[1])].append(idx)

    clusters: dict[int, list[int]] = defaultdict(list)
    for idx in range(n):
        clusters[uf.find(idx)].append(idx)

    return list(clusters.values()), pair_scores


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Find exact and ~90% near-duplicate questions in the dataset."
    )
    parser.add_argument(
        "--dataset-dir",
        type=Path,
        default=DEFAULT_DATASET_DIR,
        help="Path to the dataset directory (default: dataset/).",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=0.90,
        help="Similarity threshold between 0 and 1 (default: 0.90).",
    )
    parser.add_argument(
        "--scope",
        choices=("first", "all"),
        default="first",
        help="Analyze only each conversation's first question or all user questions.",
    )
    parser.add_argument(
        "--max-groups",
        type=int,
        default=25,
        help="Maximum number of duplicate groups to print (default: 25).",
    )
    parser.add_argument(
        "--output-csv",
        type=Path,
        default=DEFAULT_OUTPUT_DIR / "duplicate_questions.csv",
        help="Path to save the CSV report (default: output/duplicate_questions.csv).",
    )
    parser.add_argument(
        "--output-json",
        type=Path,
        default=None,
        help="Optional path to save the full report as JSON.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    records, stats = load_conversations(args.dataset_dir)
    print(
        f"Loaded {stats.records_loaded:,} conversations from {stats.files_read} files "
        f"(skipped {stats.skipped_lines} non-record lines)."
    )
    print(f"Using similarity backend: {_BACKEND} (threshold={args.threshold:.0%})")

    # Map normalized question -> list of (raw_text, source_file, line_number)
    occurrences: dict[str, list[tuple[str, str, int]]] = defaultdict(list)
    total_questions = 0
    for rec in records:
        user_msgs = rec.user_messages
        if not user_msgs:
            continue
        selected = user_msgs[:1] if args.scope == "first" else user_msgs
        for q in selected:
            norm = normalize_text(q)
            if not norm:
                continue
            occurrences[norm].append((q, rec.source_file, rec.line_number))
            total_questions += 1

    exact_dup_norms = sum(1 for items in occurrences.values() if len(items) > 1)
    exact_dup_rows = sum(len(items) - 1 for items in occurrences.values() if len(items) > 1)

    unique_norms = list(occurrences.keys())
    clusters, pair_scores = find_duplicate_groups(unique_norms, threshold=args.threshold)

    # Keep only groups that represent duplicates (either >1 unique variant or >1 occurrence).
    dup_groups = []
    for member_indices in clusters:
        total_count = sum(len(occurrences[unique_norms[i]]) for i in member_indices)
        if total_count <= 1:
            continue
        member_indices_sorted = sorted(
            member_indices, key=lambda i: len(occurrences[unique_norms[i]]), reverse=True
        )
        rep_norm = unique_norms[member_indices_sorted[0]]
        rep_text = occurrences[rep_norm][0][0]
        source_files = sorted(
            {src for i in member_indices_sorted for _, src, _ in occurrences[unique_norms[i]]}
        )
        variants = [
            {
                "text": occurrences[unique_norms[i]][0][0],
                "count": len(occurrences[unique_norms[i]]),
                "similarity": 1.0
                if i == member_indices_sorted[0]
                else round(
                    pair_scores.get(
                        (min(i, member_indices_sorted[0]), max(i, member_indices_sorted[0])),
                        similarity_ratio(rep_norm, unique_norms[i]),
                    ),
                    4,
                ),
            }
            for i in member_indices_sorted
        ]
        dup_groups.append(
            {
                "total_count": total_count,
                "unique_variants": len(member_indices_sorted),
                "representative": rep_text,
                "source_files_count": len(source_files),
                "source_files_sample": source_files[:5],
                "variants": variants,
            }
        )

    dup_groups.sort(key=lambda g: (g["total_count"], g["unique_variants"]), reverse=True)
    near_dup_groups = [g for g in dup_groups if g["unique_variants"] > 1]
    redundant_questions = sum(g["total_count"] - 1 for g in dup_groups)

    print(f"\nTotal questions scanned ({args.scope}): {total_questions:,}")
    print(f"Unique normalized questions: {len(unique_norms):,}")
    print(f"Exact duplicate groups: {exact_dup_norms:,} ({exact_dup_rows:,} redundant copies)")
    print(
        f"Total duplicate groups at >= {args.threshold:.0%}: {len(dup_groups):,} "
        f"({redundant_questions:,} redundant copies, "
        f"{len(near_dup_groups):,} groups with near-duplicate variants)"
    )

    print(f"\nTop {min(args.max_groups, len(dup_groups))} duplicate groups:")
    for rank, group in enumerate(dup_groups[: args.max_groups], start=1):
        kind = "near" if group["unique_variants"] > 1 else "exact"
        print(
            f"  {rank:>2}. [{group['total_count']:>4}x | {group['unique_variants']} var | "
            f"{kind} | {group['source_files_count']} files] {group['representative'][:100]}"
        )
        if group["unique_variants"] > 1:
            for var in group["variants"][1:4]:
                print(
                    f"        - ({var['similarity']:.1%}, {var['count']}x) {var['text'][:95]}"
                )

    args.output_csv.parent.mkdir(parents=True, exist_ok=True)
    with args.output_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "group_id",
                "total_count",
                "unique_variants",
                "variant_count",
                "similarity_to_rep",
                "representative",
                "variant_text",
                "source_files_count",
            ]
        )
        for gid, group in enumerate(dup_groups, start=1):
            for var in group["variants"]:
                writer.writerow(
                    [
                        gid,
                        group["total_count"],
                        group["unique_variants"],
                        var["count"],
                        f"{var['similarity']:.4f}",
                        group["representative"],
                        var["text"],
                        group["source_files_count"],
                    ]
                )
    print(f"\nSaved CSV report to {args.output_csv}")

    if args.output_json:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(
            json.dumps(
                {
                    "threshold": args.threshold,
                    "scope": args.scope,
                    "total_questions": total_questions,
                    "unique_normalized": len(unique_norms),
                    "duplicate_groups_count": len(dup_groups),
                    "redundant_questions": redundant_questions,
                    "groups": dup_groups,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        print(f"Saved JSON report to {args.output_json}")


if __name__ == "__main__":
    main()
