"""Run all dataset analysis scripts sequentially."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent

PIPELINE = [
    "find_duplicate_questions.py",
    "chart_question_starts.py",
    "chart_answer_starts.py",
    "chart_conversation_depth.py",
]


def main() -> None:
    for script_name in PIPELINE:
        script_path = SCRIPTS_DIR / script_name
        print("=" * 72)
        print(f"Running {script_name}")
        print("=" * 72)
        result = subprocess.run([sys.executable, str(script_path)], check=False)
        if result.returncode != 0:
            raise SystemExit(result.returncode)
        print()


if __name__ == "__main__":
    main()
