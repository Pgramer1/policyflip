"""Do the near-identical sets help, or is variety enough? (log E10). Written before any result. Usage: python scripts/no_sets_report.py"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from scripts.final_report import MODELS, main

SINGLE = "Many, no sets"
if __name__ == "__main__":
    main({SINGLE: [f"results/final_single_{s}.jsonl" for s in (1, 2, 3)], "Many rulebooks": MODELS["Many rulebooks"],
          "Fixed rulebook": MODELS["Fixed rulebook"]},
         pairs=((SINGLE, "Many rulebooks"), (SINGLE, "Fixed rulebook"), ("Many rulebooks", "Fixed rulebook")))
