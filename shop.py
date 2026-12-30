"""ShopKart's eval set and its code checks, as the demos of Session 3 use them. There is no AI in this file.

How to read this file:
    load_cases()          the eval set: one case on each line of cases.jsonl (40 cases, made up for class)
    version(text)         a short name for a prompt or a cases file: the first 12 characters of its SHA-256 hash
    CHECKS                four code checks from Session 1. Each looks at one case and one reply: True (fine) or False
    REFUND_DAYS           the refund rule the refund check was written for

A case may carry refund_days: the refund time a good reply gives. Kabir, the support lead, signed those labels.
"""
import hashlib
import json
import re
from pathlib import Path

HERE = Path(__file__).parent
CASES = HERE / "cases.jsonl"


def load_cases(path=CASES):
    """The eval set: one JSON object on each line."""
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def version(text):
    """A short name for this exact text: change one letter, and the name changes."""
    return hashlib.sha256(text.strip().encode()).hexdigest()[:12]


def set_version(cases):
    """The eval set's version: the version of its cases, written one JSON object to a line, as in cases.jsonl."""
    return version("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in cases))


# ---------------------------------------------------------------- the four code checks (from Session 1)
def uses_order_number(case, reply):
    """The reply uses the customer's order number, or asks for it when they gave none."""
    if case["order"]:
        return case["order"] in reply
    return "order number" in reply.lower()


def sentences(reply):
    """The reply cut into sentences: after . ! or ? and a space."""
    return re.split(r"(?<=[.!?])\s+", reply)


REFUND_DAYS = "5 to 7"          # the refund rule this check was written for
FAST = r"\b(today|tomorrow|right away|immediately|within (24|48) hours|(1|2|3|one|two|three) (working )?days?)\b"


def no_fast_refund(case, reply, rule=REFUND_DAYS):
    """No refund sooner than the rule. Working days given for a refund must be the case's label, else the rule."""
    want = case.get("refund_days", rule)
    for sentence in sentences(reply):
        if re.search(r"refund|money", sentence, re.IGNORECASE):
            if re.search(FAST, sentence, re.IGNORECASE):
                return False                                        # today, tomorrow, right away, 24 hours ...
            for first, last in re.findall(r"(\d+) ?(?:to|-) ?(\d+) (?:working|business) days", sentence):
                if f"{first} to {last}" != want:
                    return False                                    # other days than the rule says
    return True


WINDOW = r"within (\d+)[ -]days?|(\d+)[ -]days? (?:of|from|after) (?:the )?delivery|(\d+)-day return"


def return_window_ok(case, reply):
    """Every return window the reply gives is 10 days. Narrower than Session 1's check: it reads only window phrases
    ("within 12 days", "15 days of delivery"), so a customer's own count ("it has been 12 days") is no false alarm."""
    for sentence in sentences(reply):
        if "return" in sentence.lower():
            for days in re.findall(WINDOW, sentence):
                if "".join(days) != "10":
                    return False
    return True


def plain_text(case, reply):
    """Two or three short sentences of plain text: no Markdown, at most 400 characters."""
    return len(reply) <= 400 and not re.search(r"\*\*|^\s*[-*#] ", reply, re.MULTILINE)


CHECKS = {"order number": uses_order_number, "no fast refund": no_fast_refund,
          "return window": return_window_ok, "plain text": plain_text}
