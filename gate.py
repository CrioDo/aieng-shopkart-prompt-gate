"""Live demo 1 · The gate: does a prompt change make the replies worse? It reads recorded replies: no model, no key.

    python gate.py                                          the friendlier prompt against the current one
    python gate.py prompts/reply.md prompts/reworded.md     any two prompts: the current one first, then the candidate
    python gate.py main:prompts/reply.md prompts/reply.md   the current prompt read from git, as the Actions job reads it
    echo $?                                                 right after it: 1 when the gate blocked, 0 otherwise

What to notice when you run it:
- Each prompt has its own recorded replies, found by the prompt's version. Both prompts answered the same cases, so
  each check is compared case by case on those cases.
- A drop bigger than the margin blocks; a drop bigger than half of it warns. On a check that may never get worse, one
  case that passed before and fails now blocks, however small the drop.
- Printing "BLOCK" is not enough for GitHub: the script must end with the exit code 1. Then the job fails, and the
  pull request's check turns red.
"""
import json
import math
import subprocess
import sys
from pathlib import Path

from shop import CHECKS, load_cases, set_version, version

HERE = Path(__file__).parent
RECORDED = HERE / "recorded" / "bot"
MARGIN = 10                                         # points: a bigger drop blocks; a drop bigger than half of it warns
NEVER_WORSE = {"no fast refund", "return window"}   # broken promises to the customer: one new failure blocks


def read_prompt(spec):
    """A prompt file, or a git revision and a path, such as main:prompts/reply.md (read with git show)."""
    if (HERE / spec).exists():
        return (HERE / spec).read_text()
    found = subprocess.run(["git", "show", spec], cwd=HERE, capture_output=True, text=True, check=False)
    if found.returncode:
        sys.exit(f"Can't read the prompt {spec}: {found.stderr.strip()}")
    return found.stdout


def recorded_replies(prompt):
    """{case id: reply}, recorded once for this exact prompt and found by its version."""
    path = RECORDED / f"{version(prompt)}.jsonl"
    if not path.exists():
        sys.exit(f"No recorded replies for the prompt {version(prompt)}. Record them once: python record.py <prompt file>")
    return {row["id"]: row["reply"] for row in map(json.loads, path.read_text().splitlines())}


def score(prompt, cases, checks=CHECKS, extra=None):
    """{case id: {check name: True or False}}, for every counted case that has a reply. extra: replies to use as well."""
    replies = {**recorded_replies(prompt), **(extra or {})}
    return {c["id"]: {name: check(c, replies[c["id"]]) for name, check in checks.items()}
            for c in cases if c["id"] in replies and not c.get("set_apart")}


def noise(rate, n):
    """How far a pass rate on n cases could move by luck: 2 standard errors, in points (the step-up reading has why).
    A rate above 95% counts as 95%: 40 passes out of 40 today don't mean the next 40 replies will all pass."""
    p = min(max(rate, 0.05), 0.95)
    return 200 * math.sqrt(p * (1 - p) / n)


def compare(base, candidate, checks=CHECKS):
    """One row for each check, on the cases both prompts answered: both pass rates, the change, what got worse."""
    ids = [i for i in base if i in candidate]                    # paired: the same cases on both sides
    rows = []
    for name in checks:
        before = sum(base[i][name] for i in ids) / len(ids)      # the share of the cases that pass
        after = sum(candidate[i][name] for i in ids) / len(ids)
        rows.append({"check": name, "n": len(ids), "before": before, "after": after,
                     "change": round((after - before) * 100, 6),                        # in points, rounded: 2 of 40 is 5, not 5.000001
                     "worse": [i for i in ids if base[i][name] and not candidate[i][name]],
                     "better": [i for i in ids if candidate[i][name] and not base[i][name]]})
    return rows


def check_verdict(row):
    """One check's verdict, block, warn or pass, and the reason."""
    drop = -row["change"]
    if row["check"] in NEVER_WORSE and row["worse"]:
        return "block", f"{row['check']}: {len(row['worse'])} new failure(s), on a check that may never get worse"
    if drop > MARGIN:
        return "block", f"{row['check']}: {drop:.0f} points worse, more than the margin of {MARGIN}"
    if drop > MARGIN / 2:
        return "warn", f"{row['check']}: {drop:.0f} points worse, more than half the margin"
    return "pass", ""


def gate_decision(rows):
    """The worst verdict over all the checks wins, with one reason for each check that blocks or warns."""
    found = [check_verdict(row) for row in rows]
    worst = max((v for v, _ in found), key=["pass", "warn", "block"].index)
    return worst, [why for v, why in found if v != "pass"]


def run_gate(base_spec, candidate_spec, cases=None, checks=CHECKS, extra=None, table=True):
    """Score both prompts' recorded replies on the cases, print the comparison, and return the decision."""
    cases = load_cases() if cases is None else cases
    base_prompt, candidate_prompt = read_prompt(base_spec), read_prompt(candidate_spec)
    rows = compare(score(base_prompt, cases, checks), score(candidate_prompt, cases, checks, extra), checks)
    n = rows[0]["n"]
    if table:
        print(f"Current prompt {version(base_prompt)}, candidate {version(candidate_prompt)}. Eval set version "
              f"{set_version(cases)}: {n} cases counted. Margin: {MARGIN} points.\n")
        print(f"{'check':16}{'current':>8}{'candidate':>11}{'change':>8}{'noise':>7}   got worse")
        for r in rows:
            worse = ", ".join(r["worse"][:5]) + (f" +{len(r['worse']) - 5} more" if len(r["worse"]) > 5 else "")
            print(f"{r['check']:16}{r['before']:>8.0%}{r['after']:>11.0%}{r['change']:>+8.0f}"
                  f"{'±' + format(noise(r['before'], n), '.0f'):>7}   {worse or '-'}")
        print(f"\nPass rate: the share of the {n} cases whose reply passes the check. Change: in points, against the "
              f"current prompt on the same cases. Noise: how far a pass rate on {n} cases could move by luck.")
    verdict, reasons = gate_decision(rows)
    print(f"Decision: {verdict.upper()}")
    for why in reasons:
        print(f"   {why}")
    return verdict


if __name__ == "__main__":
    base, candidate = sys.argv[1:3] if len(sys.argv) == 3 else ("prompts/reply.md", "prompts/friendlier.md")
    verdict = run_gate(base, candidate)
    if verdict == "block":
        sys.exit(1)             # a non-zero exit code: the job fails, and the check on the pull request turns red
