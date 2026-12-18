"""Is it sound enough to print? Half of Read comes from independent writers, small outlets and preprints, which no big
newsroom has vetted, so those stories and every paper are checked before they are written:

1. Papers are looked up in Crossref (the public register of papers, free, no key): a retracted or withdrawn paper, or
   one with an expression of concern, is dropped, and whether it is peer reviewed or a preprint is noted for the rater, the writer and the reader.
2. Anything whose text can't actually be read (a paywall teaser) is dropped: it can't be checked.
3. The rating model gives a 0-10 "trust" mark for evidence and method; below TRUST_BAR the story is dropped,
   however interesting it is.
"""
import re

import requests

TRUST_BAR = 6
MIN_WORDS = 150

TRUST_RULES = """Also give each story "trust" (0-10): would a careful expert accept its main claims on the evidence shown in the source text?
- Paper: a sound method for the claim, adequate sample or data, conclusions that don't outrun the results,
  limitations admitted. A tiny, uncontrolled or purely speculative study is 0-4. Not being peer reviewed yet costs a
  point or two and is not disqualifying by itself.
- Independent article: first-hand reporting, data, documents or named sources, or a careful argument by someone who
  shows their working. Unsupported assertion, conspiracy, partisan polemic, promotion or medical advice without
  evidence is 0-4.
- Established outlet: confirmed, attributed facts score high; rumour scores low.
Judge the evidence, not how famous the outlet is. "concern" is the main weakness in under 15 words."""


def paper_doi(url: str):
    m = re.search(r"10\.\d{4,9}/[^\s?#&]+", url)
    if m:
        return re.sub(r"(v\d+)?(\.(full|abstract|short|pdf))*/?$", "", m.group(0))
    m = re.search(r"nature\.com/articles/([\w.-]+)", url)
    return "10.1038/" + m.group(1) if m else None


def check_paper(item) -> tuple:
    """(note for the rater, writer and reader; reason to drop it, or "")"""
    url, title = item["url"], item["title"]
    if re.match(r"\W*(retracted|withdrawn|retraction|expression of concern)\b", title, re.I):
        return "", "retracted or withdrawn"
    if "arxiv.org" in url:
        return "Preprint, not yet peer reviewed", ""
    if "nber.org" in url:
        return "Working paper, not yet peer reviewed", ""
    doi = paper_doi(url)
    if not doi:
        return "", ""
    preprint = re.search(r"(bio|med)rxiv\.org|osf\.io|ssrn\.com", url)
    try:
        r = requests.get(f"https://api.crossref.org/works/{doi}", timeout=20)
        r.raise_for_status()
        m = r.json()["message"]
    except Exception:                                     # brand new, or Crossref is down: say only what we know
        return ("Preprint, not yet peer reviewed" if preprint else ""), ""
    notices = [u.get("type", "") for u in m.get("updated-by", [])]
    if any(re.search(r"retract|withdraw|removal|concern", t.replace("_", " "), re.I) for t in notices):
        return "", "retracted, withdrawn or under an expression of concern"
    if preprint or m.get("type") == "posted-content":
        return "Preprint, not yet peer reviewed", ""
    journal = (m.get("container-title") or [""])[0]
    return (f"Published in {journal}" if journal and m.get("type") == "journal-article" else ""), ""


def check_story(s) -> str:
    """Adds a "check" note to each paper, removes unusable sources, and returns why the story must go ("" = fine)."""
    keep, why = [], ""
    for it, text in zip(s["items"], s["texts"]):
        bad = ""
        if it["kind"] == "research":
            it["check"], bad = check_paper(it)
        if not bad and (it.get("indie") or it["kind"] == "research") and len(text.split()) < MIN_WORDS:
            bad = "only a teaser could be read, so it can't be checked"
        if bad:
            why = why or bad
        else:
            keep.append((it, text))
    if not keep or keep[0][0] is not s["items"][0]:       # the source the story rests on failed
        return why
    s["items"], s["texts"] = [k[0] for k in keep], [k[1] for k in keep]
    return ""


def trusted(s) -> bool:
    """Independent stories and papers need a trust mark of TRUST_BAR or more; no mark means not checked, so no."""
    if not (s["items"][0].get("indie") or s["items"][0]["kind"] == "research"):
        return True
    try:
        return float(s.get("trust")) >= TRUST_BAR
    except (TypeError, ValueError):
        return False
