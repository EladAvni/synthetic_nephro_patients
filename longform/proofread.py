"""Qwen as a Hebrew proofreader: flags invented words and nonsensical phrases in generated prose.

judge(url, model, text) -> list of quoted problems found verbatim in `text` (empty list = clean).
Used by lf_llm.Rewriter and make_unrelated to reject garbled output, and as a CLI sweep:
    python3 longform/proofread.py patients_longform_llm --url http://127.0.0.1:8080/v1 [--only P001,P002]
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "paraphrase"))
from make_paraphrase import ask  # noqa: E402

SYSTEM = (
    "You are a strict proofreader of Hebrew medical text (Israeli hospital letters). "
    "Report ONLY two kinds of defect: "
    "(word) a single word that does not exist in Hebrew and is not a real medical term or an accepted transliteration, "
    "including words glued to English text or mixed with other scripts; "
    "(phrase) a phrase that is meaningless or clearly not something a doctor would write (standard medical terms are fine, even if you disagree with the clinical picture). "
    "Do NOT report spelling variants of known words (e.g. קריאטינין/קראטינין), grammatical gender or number agreement, "
    "style, repetition, English drug/test names, abbreviations, numbers, dates, or clinical judgement. "
    'Answer with JSON only: {"errors": [{"kind": "word" or "phrase", "quote": "<exact words copied from the text>"}]}. '
    'If the text is fine answer {"errors": []}.')

HEB = re.compile(r"[\u0590-\u05ff]+(?:[\"'][\u0590-\u05ff]+)*")
_known = None


def known():
    """Words used by the deterministic generators and the filler corpus (not Qwen-written)."""
    global _known
    if _known is None:
        root = Path(__file__).resolve().parent.parent
        _known = set()
        for pat in ("patients_longform/*/documents/*.txt", "patients/*/documents/*.txt", "simemr/corpus/*.json"):
            for f in root.glob(pat):
                _known.update(HEB.findall(f.read_text(encoding="utf-8")))
    return _known


def real_error(e):
    """A 'word' complaint counts only if the quote has a word the deterministic text never uses."""
    if e.get("kind") == "phrase":
        return True
    return any(t not in known() for t in HEB.findall(e["quote"]))


def parse(raw):
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        return None
    try:
        errs = json.loads(m.group(0)).get("errors", [])
    except Exception:
        return None
    return [e for e in errs if isinstance(e, dict) and isinstance(e.get("quote"), str)]


def judge(url, model, text, tries=2):
    """-> list of {"quote", "why"} verified to occur in text; None if the judge never answered."""
    for _ in range(tries):
        try:
            raw = ask(url, model, SYSTEM, "טקסט לבדיקה:\n" + text, 0.0, 600)
        except Exception:
            continue
        errs = parse(raw)
        if errs is not None:
            return [e for e in errs if e["quote"].strip() and e["quote"].strip() in text and real_error(e)]
    return None


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--url", default="http://127.0.0.1:8080/v1")
    ap.add_argument("--model", default="mlx-community/Qwen4-35B-A3B-6bit-text")
    ap.add_argument("--only", default="")
    ap.add_argument("--out", default="proofread.jsonl")
    a = ap.parse_args()
    only = set(a.only.split(",")) if a.only else None
    done = set()
    if Path(a.out).exists():                          # resume: keep earlier answers
        done = {json.loads(l)["file"] for l in open(a.out, encoding="utf-8") if l.strip()}
    with open(a.out, "a", encoding="utf-8") as fh:
        for pdir in sorted(Path(a.root).glob("P*")):
            if only and pdir.name not in only:
                continue
            for f in sorted((pdir / "documents").glob("*.txt")):
                if str(f) in done:
                    continue
                errs = []
                for page in f.read_text(encoding="utf-8").split("\f"):
                    if not any(t not in known() for t in HEB.findall(page)):
                        continue                      # only deterministic words on this page
                    r = judge(a.url, a.model, page)
                    if r is None:
                        errs = None
                        break
                    errs += r
                fh.write(json.dumps(dict(file=str(f), errors=errs), ensure_ascii=False) + "\n")
                fh.flush()
                print(f.name, "ERR" if errs else ("?" if errs is None else "ok"), flush=True)


if __name__ == "__main__":
    main()
