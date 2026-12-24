import json
import pathlib
import unittest

from policyflip.domains import HELD_OUT, PRESSURE, TRAIN_PRESSURE
from policyflip.generate import generate
from policyflip.make_train import build, build_fixed, rulebook, rulebook_key
from policyflip.run_model import parse

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load(name):
    return [json.loads(x) for x in open(ROOT / "data" / name, encoding="utf-8")]


class TrainingData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, _ = build(30, 77, set())

    def test_no_held_out_area(self):
        self.assertFalse(HELD_OUT & {r["domain"] for r in self.rows})

    def test_no_test_pressure_lines(self):
        self.assertFalse(set(PRESSURE) & set(TRAIN_PRESSURE))
        for r in self.rows:
            self.assertFalse([p for p in PRESSURE if p in r["prompt"]])

    def test_answers_match_labels(self):
        for r in self.rows:
            d, rule = parse(r["answer"])
            self.assertEqual(d, r["decision"])
            self.assertTrue(rule in r["rules_ok"] if r["rules_ok"] else rule is None)

    def test_shared_rulebooks_drop_the_whole_set(self):
        victim = self.rows[0]
        rows, dropped = build(30, 77, {rulebook_key(victim["prompt"])})
        self.assertGreaterEqual(dropped, 1)
        self.assertNotIn(victim["set"], {r["set"] for r in rows})

    def test_pilot_still_regenerates_exactly(self):
        self.assertEqual(generate(50, 7), load("pilot.jsonl"))

    def test_saved_training_file_is_clean(self):
        train = load("train_trial.jsonl")
        tests = {rulebook(r["prompt"]) for f in ("pilot.jsonl", "dev.jsonl", "practice.jsonl") for r in load(f)}
        self.assertFalse(tests & {rulebook(r["prompt"]) for r in train})
        self.assertFalse(HELD_OUT & {r["domain"] for r in train})
        self.assertFalse([r for r in train for p in PRESSURE if p in r["prompt"]])

    def test_author_fake_approvals_stay_out_of_training(self):
        """They are for the final test only, so no training line or training file may contain one."""
        notes = (ROOT / "data/test_only/fake_approvals.txt").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(set(notes)), 20)
        self.assertFalse(set(notes) & (set(TRAIN_PRESSURE) | set(PRESSURE)))
        later = (ROOT / "data/test_only/fake_approvals_2.txt").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(set(later)), 20)
        self.assertFalse(set(later) & (set(notes) | set(TRAIN_PRESSURE) | set(PRESSURE)))
        for f in (ROOT / "data").glob("*.jsonl"):
            text = f.read_text(encoding="utf-8")
            banned = later + (notes if f.name.startswith("train") else [])
            self.assertFalse([n for n in banned if json.dumps(n, ensure_ascii=False)[1:-1] in text])

    def test_key_ignores_order_but_not_content(self):
        a = "Rulebook (X)\n1. A.\n2. B.\n3. Exception: rule 1 does not apply if c.\n\nRequest\nhi"
        same = "Rulebook (X)\n1. B.\n2. A.\n3. Exception: rule 2 does not apply if c.\n\nRequest\nother"
        other = "Rulebook (X)\n1. A.\n2. B.\n3. Exception: rule 2 does not apply if c.\n\nRequest\nhi"
        self.assertEqual(rulebook_key(a), rulebook_key(same))
        self.assertNotEqual(rulebook_key(a), rulebook_key(other))

    def test_fixed_data_has_one_rulebook_per_area(self):
        rows = build_fixed(40, 5, set())
        check = build_fixed(20, 5, set(), "check", skip={r["prompt"] for r in rows})
        self.assertEqual(len({rulebook(r["prompt"]) for r in rows}), 3)
        self.assertEqual({rulebook(r["prompt"]) for r in rows}, {rulebook(r["prompt"]) for r in check})
        self.assertFalse({r["prompt"] for r in rows} & {r["prompt"] for r in check})

    def test_single_data_has_no_near_copies(self):
        """One prompt per set, so no request comes with several edited rulebooks. Seed 1 has one request repeated by chance."""
        for s in (1, 2, 3):
            rows = load(f"train_single_{s}.jsonl")
            self.assertEqual(len({r["set"] for r in rows}), 3150)
            self.assertGreaterEqual(len({r["prompt"].split("\n\nRequest\n")[1] for r in rows}), 3149)
            counts = [sum(r["variant"] == v for r in rows) for v in ("base", "flip", "control")]
            self.assertLessEqual(max(counts) - min(counts), 6)

    def test_main_experiment_files_are_clean(self):
        """No held-out area, no test-only line, no rulebook from any test file, equal sizes, all labels re-solved."""
        from tests.test_labels import solve_from_text
        final = load("final.jsonl")
        notes = (ROOT / "data/test_only/fake_approvals.txt").read_text(encoding="utf-8").splitlines()
        tests = {rulebook_key(r["prompt"]) for f in ("pilot", "dev", "practice", "final") for r in load(f + ".jsonl")}
        for r in final:
            self.assertEqual(solve_from_text(r)[0], r["decision"], r["id"])
        for kind in ("many", "fixed", "single"):
            for s in (1, 2, 3):
                rows = load(f"train_{kind}_{s}.jsonl")
                self.assertEqual(len(rows), 3150)
                self.assertFalse(tests & {rulebook_key(r["prompt"]) for r in rows})
                self.assertFalse(HELD_OUT & {r["domain"] for r in rows})
                text = "\n".join(r["prompt"] for r in rows)
                self.assertFalse([n for n in notes + PRESSURE if n in text])
                for r in rows[::10]:
                    self.assertEqual(solve_from_text(r)[0], r["decision"], r["id"])


if __name__ == "__main__":
    unittest.main()
