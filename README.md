# BR-AI-Dataset-NonCode

## Analysis Scripts

Scripts live in [`scripts/`](scripts/) and write reports and charts to `output/` (gitignored).

### Setup

```bash
pip install -r requirements.txt
```

Or run directly with [`uv`](https://docs.astral.sh/uv/) (no virtualenv needed):

```bash
uv run --no-project --with matplotlib --with rapidfuzz python scripts/run_all.py
```

### Individual Scripts

| Script | Description | Default Output |
| --- | --- | --- |
| `scripts/validate_dataset.py` | Validates JSONL formatting, message schema, turn counts, metadata keys, overlapping filenames, and exact duplicate conversations | `output/validation_report.json` |
| `scripts/find_duplicate_questions.py` | Finds exact and near-duplicate (~90%) questions (`--threshold`, `--scope first\|all`, `--output-json`) | `output/duplicate_questions.csv` |
| `scripts/analyze_template_phrases.py` | Detects heavily repeated boilerplate assistant messages and closing sentences | `output/template_phrases.csv` |
| `scripts/chart_question_starts.py` | Bar chart of the most used question starts (`--words`, `--top`, `--scope first\|all`) | `output/question_starts.png` |
| `scripts/chart_answer_starts.py` | Bar chart of the most used assistant answer starts (`--words`, `--top`, `--scope first\|all`) | `output/answer_starts.png` |
| `scripts/chart_conversation_depth.py` | Graphs of conversation depth in rounds (overall distribution & average by subject) | `output/conversation_depth_distribution.png`, `output/conversation_depth_by_subject.png` |
| `scripts/chart_metadata_distribution.py` | Distribution charts for subject, educational level/grade, and conversation type | `output/subject_distribution.png`, `output/educational_level_grade.png`, `output/conversation_type_distribution.png` |
| `scripts/chart_message_lengths.py` | Histograms and percentiles comparing user vs. assistant message lengths (words & characters) | `output/message_lengths.png` |
| `scripts/run_all.py` | Runs all eight analysis scripts sequentially | All files above |
