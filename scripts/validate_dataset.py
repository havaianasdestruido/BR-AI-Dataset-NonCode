"""Validate dataset schema, formatting, metadata consistency, and duplicates."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from dataset_loader import (
    DEFAULT_DATASET_DIR,
    DEFAULT_OUTPUT_DIR,
    list_dataset_files,
)

REQUIRED_METADATA_KEYS = {
    "language",
    "subject",
    "educational_level",
    "conversation_type",
    "turn_count",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate JSONL formatting, message structure, and metadata consistency."
    )
    parser.add_argument(
        "--dataset-dir",
        type=Path,
        default=DEFAULT_DATASET_DIR,
        help="Path to the dataset directory (default: dataset/).",
    )
    parser.add_argument(
        "--output-json",
        type=Path,
        default=DEFAULT_OUTPUT_DIR / "validation_report.json",
        help="Path to save the validation report JSON (default: output/validation_report.json).",
    )
    return parser.parse_args()


def _conversation_hash(messages: list[dict[str, object]]) -> str:
    canonical = json.dumps(
        [(m.get("role"), str(m.get("content", "")).strip()) for m in messages],
        ensure_ascii=False,
    )
    return hashlib.sha1(canonical.encode("utf-8")).hexdigest()


def main() -> None:
    args = parse_args()
    files = list_dataset_files(args.dataset_dir)

    stem_groups: dict[str, list[str]] = defaultdict(list)
    for p in files:
        stem_groups[p.stem].append(p.name)
    overlapping_stems = {stem: names for stem, names in stem_groups.items() if len(names) > 1}

    issue_counts: Counter[str] = Counter()
    issue_samples: dict[str, list[dict[str, object]]] = defaultdict(list)
    seen_hashes: dict[str, list[str]] = defaultdict(list)
    missing_meta_keys: Counter[str] = Counter()
    languages: Counter[str] = Counter()
    total_valid = 0

    def record_issue(kind: str, file_name: str, line_no: int, detail: str) -> None:
        issue_counts[kind] += 1
        if len(issue_samples[kind]) < 5:
            issue_samples[kind].append({"file": file_name, "line": line_no, "detail": detail})

    for path in files:
        raw_text = path.read_text(encoding="utf-8-sig")
        for line_no, raw_line in enumerate(raw_text.splitlines(), start=1):
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith("```"):
                record_issue("markdown_fence", path.name, line_no, line[:40])
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError as exc:
                record_issue("invalid_json", path.name, line_no, str(exc))
                continue

            if not isinstance(payload, dict):
                record_issue("non_object_record", path.name, line_no, type(payload).__name__)
                continue

            messages = payload.get("messages")
            if not isinstance(messages, list) or not messages:
                record_issue("missing_or_empty_messages", path.name, line_no, "empty messages")
                continue

            total_valid += 1
            prev_role: str | None = None
            has_msg_error = False
            for idx, msg in enumerate(messages):
                if not isinstance(msg, dict):
                    record_issue("invalid_message_item", path.name, line_no, f"idx={idx}")
                    has_msg_error = True
                    continue
                role = msg.get("role")
                content = msg.get("content")
                if role not in {"user", "assistant", "system"}:
                    record_issue("invalid_role", path.name, line_no, f"role={role!r}")
                    has_msg_error = True
                if not isinstance(content, str) or not content.strip():
                    record_issue("empty_content", path.name, line_no, f"idx={idx}, role={role!r}")
                    has_msg_error = True
                if prev_role is not None and role == prev_role:
                    record_issue("consecutive_same_role", path.name, line_no, f"role={role!r} at {idx}")
                prev_role = role

            if messages[0].get("role") != "user":
                record_issue("does_not_start_with_user", path.name, line_no, str(messages[0].get("role")))
            if messages[-1].get("role") != "assistant":
                record_issue("does_not_end_with_assistant", path.name, line_no, str(messages[-1].get("role")))

            if not has_msg_error:
                seen_hashes[_conversation_hash(messages)].append(f"{path.name}:{line_no}")

            metadata = payload.get("metadata")
            if not isinstance(metadata, dict):
                record_issue("missing_metadata", path.name, line_no, "metadata not a dict")
                continue

            for key in REQUIRED_METADATA_KEYS:
                if key not in metadata or metadata[key] in (None, ""):
                    missing_meta_keys[key] += 1

            meta_turns = metadata.get("turn_count")
            if isinstance(meta_turns, int) and meta_turns != len(messages):
                record_issue(
                    "turn_count_mismatch",
                    path.name,
                    line_no,
                    f"metadata={meta_turns}, actual={len(messages)}",
                )

            lang = metadata.get("language")
            if lang:
                languages[str(lang)] += 1

    dup_conversations = {h: locs for h, locs in seen_hashes.items() if len(locs) > 1}
    redundant_conversations = sum(len(locs) - 1 for locs in dup_conversations.values())

    report = {
        "files_scanned": len(files),
        "overlapping_filename_stems": overlapping_stems,
        "valid_records": total_valid,
        "languages": dict(languages.most_common()),
        "exact_duplicate_conversations": {
            "groups": len(dup_conversations),
            "redundant_records": redundant_conversations,
            "samples": list(dup_conversations.values())[:10],
        },
        "missing_metadata_keys": dict(missing_meta_keys.most_common()),
        "issues": {
            kind: {"count": count, "samples": issue_samples[kind]}
            for kind, count in issue_counts.most_common()
        },
    }

    print(f"Files scanned: {len(files)}")
    if overlapping_stems:
        print(f"Overlapping filename stems: {overlapping_stems}")
    print(f"Valid records: {total_valid:,}")
    print(f"Languages: {dict(languages.most_common())}")
    print(
        f"Exact duplicate conversations: {len(dup_conversations):,} groups "
        f"({redundant_conversations:,} redundant copies)"
    )

    if missing_meta_keys:
        print("\nMissing/empty required metadata keys:")
        for key, count in missing_meta_keys.most_common():
            print(f"  - {key}: {count:,}")

    if issue_counts:
        print("\nIssues detected:")
        for kind, count in issue_counts.most_common():
            print(f"  - {kind}: {count:,}")
    else:
        print("\nNo structural issues detected.")

    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved validation report to {args.output_json}")


if __name__ == "__main__":
    main()
