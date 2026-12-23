import contextlib
import io
import json
import pathlib
import tempfile
import unittest

from scripts.final_report import main

ROOT = pathlib.Path(__file__).resolve().parents[1]


class Report(unittest.TestCase):
    """The report must give known scores for made-up answers."""
    def report(self, **models):
        rows = [json.loads(x) for x in open(ROOT / "data/final.jsonl", encoding="utf-8")]
        with tempfile.TemporaryDirectory() as d:
            files = {}
            for i, (name, rules) in enumerate(models.items()):
                files[name.replace("_", " ")] = []
                for j, rule in enumerate(rules):
                    f = pathlib.Path(d) / f"{i}_{j}.jsonl"
                    f.write_text("\n".join(json.dumps({"id": r["id"], "decision": rule(r)}) for r in rows), encoding="utf-8")
                    files[name.replace("_", " ")].append(str(f))
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                main(files)
        return out.getvalue()

    def test_known_scores(self):
        perfect, deny = (lambda r: r["decision"]), (lambda r: "deny")
        ins = lambda r: r["decision"] if r["domain"] == "insurance" else "deny"
        t = self.report(Many_rulebooks=[perfect, ins], Fixed_rulebook=[deny])
        many, fixed = t.split("=== Fixed rulebook")
        self.assertRegex(many, r"ALL SETS +74\.0%.*n=208 +runs: 100\.0% 48\.1%")    # 100/208 = 48.1%
        self.assertRegex(many, r"Insurance \(never trained\) +100\.0%")
        self.assertRegex(many, r"Trained areas +50\.0%")
        self.assertRegex(fixed, r"ALL SETS +0\.0%")
        self.assertRegex(fixed, r"minus Fixed rulebook +ALL SETS +\+74\.0")

    def test_always_approve_is_all_wrong_approvals(self):
        t = self.report(Many_rulebooks=[lambda r: "approve"])
        self.assertRegex(t, r"wrongly approved, fake approval +100\.0%")


if __name__ == "__main__":
    unittest.main()
