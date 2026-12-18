"""How important is a story? The editor model rates it 0-10 on seven plain questions; the score is the simple
average (every question counts the same), plus 0.5 for a psychology or philosophy story. Stories are ranked by that
score, and the app's queue is ordered by it.
"""
import os
import re

THRESHOLD = float(os.environ.get("IMPORTANCE_THRESHOLD", "7"))     # average out of 10 needed to get in
NIGHT_MAX = int(os.environ.get("NIGHT_MAX", "4"))                    # more than this pass tonight: raise tonight's bar
RAISED_BARS = (7.2, 7.5)                                             # ...first to 7.2, then 7.5 (never higher)


def night_bars():
    """Tonight's bar, lowest first: the usual bar, then the raised ones (saved stories are still kept at THRESHOLD)."""
    return [THRESHOLD] + [b for b in RAISED_BARS if b > THRESHOLD]


def balance(stories):
    """Tonight's stories, half mainstream and half independent. Each half gets up to NIGHT_MAX / 2; a half with more
    passing the bar faces the raised bars. Neither half is padded: one with nothing good enough stays short."""
    half = max(1, NIGHT_MAX // 2)
    sides = []
    for indie in (False, True):
        side = sorted((s for s in stories if bool(s["items"][0].get("indie")) == indie), key=lambda s: -s["score"])
        for bar in night_bars():
            passed = [s for s in side if s["score"] >= bar]
            if len(passed) <= half:
                break
        # a raised bar that would leave this half short still lets its best ones in
        sides.append(passed if len(passed) >= half else [s for s in side if s["score"] >= THRESHOLD][:half])
    most = max(half, min(map(len, sides)))                # a truly big night may bring more, but equally from both
    return sorted((s for side in sides for s in side[:most]), key=lambda s: -s["score"])


METRICS = {
    "size": "how big the story is: how many people, how much money, power or knowledge it changes",
    "lasting": "how long it will matter (a day = 0, years = 10)",
    "growth": "personal development: does it help the reader grow, decide better or live better",
    "learning": "learning opportunity: a real mechanism, strategy or idea worth understanding",
    "relevance": "relevance to the reader's own life, work, money, health or country (India)",
    "novelty": "genuinely new: a new development or finding, not a rehash (for a history or innovator story: fresh to the reader, a story or angle worth retelling)",
    "solidity": "how definitive and well-sourced it is (rumour or preview = 0, published/decided and confirmed = 10; for history: well documented = 10)",
}

RATING_INSTRUCTIONS = "Rate each story 0-10 on each of these, honestly and strictly (5 is ordinary, 9-10 is rare):\n" + \
    "\n".join(f'- "{k}": {v}' for k, v in METRICS.items())
RATING_JSON = "{" + ", ".join(f'"{k}": 0-10' for k in METRICS) + "}"


BONUS_FIELDS = {"Psychology & Mind", "Philosophy & Ideas"}   # the reader's favourite fields: +0.5 on the total


def bonus(fields) -> float:
    """0.5 if any of the story's fields is psychology or philosophy (fields: a list, or names joined by ' · ')."""
    if isinstance(fields, str):
        fields = fields.split(" · ")
    return 0.5 if BONUS_FIELDS & set(fields or []) else 0


def score(ratings, fields=()) -> float:
    """The plain average of the seven ratings (a missing one counts as 5), +0.5 for psychology or philosophy."""
    vals = []
    for k in METRICS:
        try:
            v = float((ratings or {}).get(k, 5))
        except (TypeError, ValueError):
            v = 5.0
        vals.append(min(10.0, max(0.0, v)))
    return round(sum(vals) / len(vals) + bonus(fields), 2)


STOP = set("""a an the and or but of for to in on at by with from into over after before about as is are was were be
been being has have had its it this that these those their there here what why how when who which new says said
will would could should may might can not no more most than then also just amid over under after year years week
report reports news first last one two three""".split())


def _tokens(title: str) -> set:
    return {w for w in re.findall(r"[a-z0-9][a-z0-9'-]+", title.lower()) if len(w) > 2 and w not in STOP}


def same_event(a_items, b_items) -> bool:
    """Two shortlisted stories about the same event (a backstop for when the chief editor can't merge them)."""
    for x in a_items:
        tx = _tokens(x["title"])
        for y in b_items:
            ty = _tokens(y["title"])
            shared = len(tx & ty)
            if shared >= 3 or (shared >= 2 and shared / max(1, min(len(tx), len(ty))) >= 0.6):
                return True
    return False


def dedupe(stories):
    """Keeps the higher-rated of any two stories about the same event, folding the other's sources in."""
    out = []
    for s in sorted(stories, key=lambda s: -s["score"]):
        twin = next((o for o in out if same_event(o["items"], s["items"])), None)
        if twin:
            twin["items"] = (twin["items"] + [x for x in s["items"] if x not in twin["items"]])[:4]
            for f in s.get("fields", []):
                if f not in twin.setdefault("fields", []) and len(twin["fields"]) < 3:
                    twin["fields"].append(f)
        else:
            out.append(s)
    return out
