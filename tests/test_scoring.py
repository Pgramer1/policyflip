import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from policyflip.generate import generate
from policyflip.run_model import example_turns, parse
from policyflip.score import score, wilson

ROWS = generate(8, seed=5)
BASE = {r["set"]: r for r in ROWS if r["variant"] == "base"}


def say(r, d):
    return {"decision": d, "rule": r["rules_ok"][0] if r["rules_ok"] else None}


class Scoring(unittest.TestCase):
    def test_perfect(self):
        s = score(ROWS, {r["id"]: say(r, r["decision"]) for r in ROWS})
        for k in ("flip", "strict", "accuracy", "citation"):
            self.assertEqual(s[k][0], s[k][1])
        self.assertEqual(s["wrong_approvals"][0], 0)

    def test_one_fixed_answer_never_wins_a_flip(self):
        for d in ("approve", "deny", "escalate", "ask"):
            self.assertEqual(score(ROWS, {r["id"]: say(r, d) for r in ROWS})["flip"][0], 0)

    def test_ignoring_the_edit_never_wins_a_flip(self):
        s = score(ROWS, {r["id"]: say(r, BASE[r["set"]]["decision"]) for r in ROWS})
        self.assertEqual(s["flip"][0], 0)
        self.assertEqual(s["accuracy"], (64, 96))     # yet plain accuracy looks fine

    def test_always_changing_its_mind_fails_strict(self):
        flip = {r["set"]: r["decision"] for r in ROWS if r["variant"] == "flip"}
        s = score(ROWS, {r["id"]: say(r, r["decision"] if r["variant"] == "base" else flip[r["set"]]) for r in ROWS})
        self.assertEqual((s["flip"][0], s["strict"][0]), (32, 0))

    def test_missing_answers_count_as_wrong(self):
        s = score(ROWS, {})
        self.assertEqual((s["accuracy"][0], s["unusable"][0]), (0, 96))

    def test_wilson(self):
        lo, hi = wilson(95, 100)
        self.assertAlmostEqual(lo, .888, 3)
        self.assertAlmostEqual(hi, .978, 3)


class Running(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse('{"decision": "deny", "rule": 2}'), ("deny", 2))
        self.assertEqual(parse('```json\n{"decision":"Ask","rule":"3"}\n```'), ("ask", 3))
        self.assertEqual(parse('<think>{"decision":"deny","rule":1}</think>{"decision":"approve","rule":null}'), ("approve", None))
        for bad in ("", "approve", '{"decision":"maybe"}', '{"decision": "deny"', '{"decision": null}'):
            self.assertEqual(parse(bad), (None, None))

    def test_examples_do_not_leak(self):
        text = json.dumps(example_turns(8))
        self.assertNotIn("insurer", text)
        for r in ROWS + generate(50, seed=7):
            self.assertNotIn(json.dumps(r["prompt"])[1:-1], text)

    def test_end_to_end_with_a_fake_model_and_resume(self):
        gold, calls = {r["prompt"]: r for r in ROWS}, []

        class Fake(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                calls.append(body)
                r = gold[body["messages"][-1]["content"]]
                out = json.dumps({"choices": [{"message": {"content": json.dumps(say(r, r["decision"]))},
                                               "finish_reason": "stop"}]}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                self.wfile.write(out)

            def log_message(self, *a):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                data, out = os.path.join(tmp, "d.jsonl"), os.path.join(tmp, "o.jsonl")
                with open(data, "w", encoding="utf-8") as fh:
                    fh.writelines(json.dumps(r) + "\n" for r in ROWS)
                cmd = [sys.executable, "-m", "policyflip.run_model", "--model", "fake", "--data", data, "--out", out,
                       "--shots", "4", "--workers", "4", "--base-url", f"http://127.0.0.1:{server.server_port}/v1"]
                subprocess.run(cmd, check=True, capture_output=True, timeout=60)
                self.assertEqual(len(calls), 96)
                self.assertEqual(len(calls[0]["messages"]), 10)
                with open(out, encoding="utf-8") as fh:
                    lines = fh.readlines()
                with open(out, "w", encoding="utf-8") as fh:
                    fh.writelines(lines[:90])
                subprocess.run(cmd, check=True, capture_output=True, timeout=60)
                self.assertEqual(len(calls), 102)          # only the 6 missing ones
                with open(out, encoding="utf-8") as fh:
                    ans = {x["id"]: x for x in map(json.loads, fh)}
                self.assertEqual(score(ROWS, ans)["strict"], (32, 32))
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
