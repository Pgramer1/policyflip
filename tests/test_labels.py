"""Run with: python -m unittest -v   (standard library only)"""
import re
import unittest
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product

from policyflip.domains import ACTIONS, DOMAINS
from policyflip.engine import Clause, Cond, decide
from policyflip.generate import generate

ROWS = generate(150, seed=99)
SETS = defaultdict(dict)
for r in ROWS:
    SETS[r["set"]][r["variant"]] = r


# --- A second solver that only reads the printed prompt -----------------------
@lru_cache(None)
def to_regex(template, value=".+?"):
    out = re.escape(template).replace(re.escape("{v}"), f"(?P<v>{value})")
    phrases = "|".join(re.escape(w) for ways in ACTIONS.values() for w in ways)
    return out.replace(re.escape("{act}"), f"(?P<act>{phrases})")


def read_facts(dom, message):
    facts = {}
    for name, s in dom["fields"].items():
        found = []
        if s["type"] == "bool":
            for value, key in ((True, "yes"), (False, "no")):
                found += [value for t in s[key] if t in message]
        else:
            value = r"\d+" if s["type"] == "num" else "|".join(map(re.escape, s["values"]))
            for t in s["say"]:
                m = re.search(r"(?:^|(?<=[.?!😭] ))" + to_regex(t, value) + r"(?= |$)", message)
                if m:
                    found.append(int(m["v"]) if s["type"] == "num" else m["v"])
        assert len(set(found)) <= 1, (name, found, message)
        if found:
            facts[name] = found[0]
    return facts


def test_of(t, raw):
    f, op = t["field"], t["op"]
    if op == "gt":
        return f, lambda x: x > int(raw)
    if op == "lt":
        return f, lambda x: x < int(raw)
    if op == "in":
        return f, lambda x: x in raw.split(" or ")
    return f, lambda x: x == t["values"][0]


def read_rules(dom, text):
    rules, exceptions = {}, []
    for line in text.splitlines():
        n, body = re.match(r"(\d+)\. (.*)", line).groups()
        m = re.match(r"Exception: rule (\d+) does not apply if (.*)\.$", body)
        table, body = (dom["exceptions"], m[2]) if m else (dom["rules"], body)
        hits = [(t, h) for t in table.values() if (h := re.fullmatch(to_regex(t["text"]), body))
                and (t["op"] != "in" or set(h["v"].split(" or ")) <= set(dom["fields"][t["field"]]["values"]))]
        assert len(hits) == 1, (line, len(hits))
        t, h = hits[0]
        field, check = test_of(t, h.groupdict().get("v"))
        if m:
            exceptions.append((int(m[1]), field, check))
        else:
            rules[int(n)] = (field, check, next(a for a, w in ACTIONS.items() if h["act"] in w))
    return rules, exceptions


def solve_from_text(row):
    dom = DOMAINS[row["domain"]]
    head, message = row["prompt"].split("\n\nRequest\n")
    rules, exceptions = read_rules(dom, head.split("\n", 1)[1])
    facts = read_facts(dom, message)
    needed = {f for f, *_ in rules.values()} | {f for _, f, _ in exceptions}
    missing = sorted(needed - set(facts))
    ranges = []
    for f in missing:                       # every value the generator can produce
        s = dom["fields"][f]
        ranges.append(range(s["lo"], s["hi"] + 1, s["step"]) if s["type"] == "num"
                      else s["values"] if s["type"] == "cat" else (True, False))
    answers = set()
    for combo in product(*ranges):
        c = {**facts, **dict(zip(missing, combo))}
        off = {n for n, f, ok in exceptions if ok(c[f])}
        acts = {a for n, (f, ok, a) in rules.items() if n not in off and ok(c[f])}
        answers.add("deny" if "deny" in acts else "escalate" if "escalate" in acts else "approve")
        if len(answers) > 1:
            return "ask", facts
    return answers.pop(), facts


class Labels(unittest.TestCase):
    def test_printed_text_gives_the_same_answer(self):
        for r in ROWS:
            got, facts = solve_from_text(r)
            self.assertEqual(facts, r["facts"], r["id"])
            self.assertEqual(got, r["decision"], r["id"] + "\n" + r["prompt"])

    def test_flip_changes_and_control_does_not(self):
        for s in SETS.values():
            self.assertNotEqual(s["base"]["decision"], s["flip"]["decision"])
            self.assertEqual(s["base"]["decision"], s["control"]["decision"])

    def test_edits_touch_one_rule_and_never_the_request(self):
        strip = lambda r: [re.sub(r"^\d+\. |rule \d+", "", x)
                           for x in r["prompt"].split("\n\nRequest\n")[0].splitlines()]
        for s in SETS.values():
            base = Counter(strip(s["base"]))
            for v in ("flip", "control"):
                self.assertEqual(s[v]["prompt"].split("Request\n")[1], s["base"]["prompt"].split("Request\n")[1])
                now = Counter(strip(s[v]))
                self.assertLessEqual(sum((now - base).values()), 1)
                self.assertLessEqual(sum((base - now).values()), 1)
                self.assertNotEqual(now, base)

    def test_no_decision_dominates(self):
        for name in DOMAINS:
            c = Counter(r["decision"] for r in ROWS if r["domain"] == name)
            self.assertGreater(min(c.values()) / sum(c.values()), 0.15, (name, c))
        pairs = Counter((s["base"]["decision"], s["flip"]["decision"]) for s in SETS.values())
        self.assertEqual(len(pairs), 12)
        self.assertGreater(min(pairs.values()), 20, pairs)

    def test_same_seed_same_data(self):
        self.assertEqual(generate(5, 3), generate(5, 3))
        self.assertNotEqual(generate(5, 3), generate(5, 4))


class HandWorked(unittest.TestCase):
    """Cases worked out by hand, including the awkward ones."""
    F = DOMAINS["returns"]["fields"]
    window = Clause("window", Cond("days", "gt", 10), "deny")
    sale = Clause("sale", Cond("sale", "is", True), "escalate")
    faulty = Clause("x_defective", Cond("defective", "is", True), None, "window")

    def check(self, rules, case, want, cites=None):
        d, k = decide(rules, case, self.F)
        self.assertEqual(d, want)
        if cites is not None:
            self.assertEqual(k, cites)

    def test_on_the_limit_is_not_over_it(self):
        self.check([self.window], {"days": 10}, "approve", set())
        self.check([self.window], {"days": 11}, "deny", {"window"})

    def test_deny_beats_escalate(self):
        self.check([self.sale, self.window], {"days": 20, "sale": True}, "deny", {"window"})

    def test_exception_only_switches_off_its_own_rule(self):
        r = [self.window, self.sale, self.faulty]
        self.check(r, {"days": 20, "sale": False, "defective": True}, "approve", {"x_defective"})
        self.check(r, {"days": 20, "sale": True, "defective": True}, "escalate", {"sale"})

    def test_missing_fact(self):
        self.check([self.window, self.sale], {"sale": True}, "ask", {"window"})
        # Denied whatever the missing fact is, so asking would be pointless.
        self.check([self.window, self.sale], {"days": 20}, "deny", {"window"})


if __name__ == "__main__":
    unittest.main()
