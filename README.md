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
| `scripts/find_duplicate_questions.py` | Finds exact and near-duplicate (~90%) questions (`--threshold`, `--scope first\|all`, `--output-json`) | `output/duplicate_questions.csv` |
| `scripts/chart_question_starts.py` | Bar chart of the most used question starts (`--words`, `--top`, `--scope first\|all`) | `output/question_starts.png` |
| `scripts/chart_answer_starts.py` | Bar chart of the most used assistant answer starts (`--words`, `--top`, `--scope first\|all`) | `output/answer_starts.png` |
| `scripts/chart_conversation_depth.py` | Graphs of conversation depth in rounds (overall distribution & average by subject) | `output/conversation_depth_distribution.png`, `output/conversation_depth_by_subject.png` |
| `scripts/run_all.py` | Runs all four analysis scripts sequentially | All files above |
