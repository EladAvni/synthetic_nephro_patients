#!/usr/bin/env python3
"""Offline corpus generator: asks a LOCAL OpenAI-compatible LLM server (e.g. mlx_lm.server) for messy
Hebrew/English free text and decorative legacy-UI snippets, validates them, and writes simemr/corpus/*.json.

SimEMR itself never calls the model at request time; it only reads the saved corpus (seed-stable).

    python3 simemr/gen_corpus.py --url http://127.0.0.1:8080/v1 --model mlx-community/Qwen4-35B-A3B-6bit-text
All content is fictional. Prompts forbid lab values, drugs and diagnoses so the filler never contradicts ground_truth.
"""
import argparse
import json
import re
import sys
import threading
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

OUT = Path(__file__).parent / "corpus"
COMMON = ("This is for a FICTIONAL test hospital record system (no real people, no real data). "
          "Write in Hebrew mixed with English abbreviations like a rushed Israeli clinic staff member. "
          "Use ONLY Hebrew and English characters, digits and basic punctuation. "
          "Do NOT mention any lab values, medication names, doses, diagnoses, injuries, falls, surgeries or hospitalizations. No names of real people, no phone numbers, "
          "no ID numbers, no URLs or emails. ")
CATS = {
    "nurse_note": (60, "Write {n} different short free-text notes (2-4 lines each) that a nurse typed into a legacy EMR "
                       "comment box: shorthand, typos, inconsistent abbreviations, mixed date formats (12/03, 3.4.24, "
                       "אתמול), things like missed phone calls, patient arrived late, fasting status, transport, mood."),
    "admin_note": (40, "Write {n} different short administrative notes (1-3 lines) a clinic secretary typed: scheduling, "
                       "rescheduling, forms, missing paperwork, insurance approval pending, parking, referrals to be sent."),
    "patient_said": (40, "Write {n} short lines (1-2 lines) recording what a patient or relative said, quoted loosely, "
                         "like 'מרגיש יותר טוב אחרי החג, but still tired'. Informal, mixed Hebrew/English, no symptoms that "
                         "name a disease."),
    "system_banner": (20, "Write {n} different one-line legacy system messages as shown on top of an old EMR page: "
                          "maintenance notices, reminders to log out, 'תקלה בהדפסה', version/footer text, sloppy wording."),
    "decor_html": (20, "Write {n} different tiny HTML snippets (each under 400 characters) that an old 2005-2012 hospital "
                       "portal might show in a sidebar or footer: a fictional notice box, a fake department phone list "
                       "(use 000-0000 style placeholders), a 'tip of the day', a hit counter, a browser-compatibility "
                       "note. Use plain table/div/font/span/br/b/i tags only; inline styles allowed; no script, no "
                       "images, no links with href other than '#'. Slightly sloppy markup (unclosed tags, nested tables) is good."),
}
FOREIGN = re.compile(r"[^\u0000-\u007f֐-׿‐-‧₪ °±×←-⇿]")
BAD = re.compile(r"https?://|www\.|@|\b\d{9}\b|\b0\d{1,2}[-\s]?\d{7}\b|<script|on\w+\s*=|javascript:|src\s*=", re.I)


def ask(url, model, prompt, temperature, lock):
    body = {"model": model, "max_tokens": 2500, "temperature": temperature, "top_p": 0.95, "min_p": 0.07,
            "chat_template_kwargs": {"enable_thinking": False}, "messages": [{"role": "user", "content": prompt}]}
    req = urllib.request.Request(url + "/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.load(r)["choices"][0]["message"]["content"] or ""


def parse(text, html):
    parts = [p.strip() for p in re.split(r"\n\s*---+\s*\n", "\n" + text + "\n")]
    out = []
    for p in parts:
        p = re.sub(r"^\s*(\d+[.)]|[-*•])\s+", "", p).strip()
        if not p or len(p) < 6 or len(p) > (900 if html else 500):
            continue
        if FOREIGN.search(p) or BAD.search(p):
            continue
        if not html and re.search(r"[<>]", p):
            continue
        if not re.search(r"[֐-׿]", p) and not html:
            continue
        out.append(p)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8080/v1")
    ap.add_argument("--model", default="mlx-community/Qwen4-35B-A3B-6bit-text")
    ap.add_argument("--per-call", type=int, default=5)
    ap.add_argument("--threads", type=int, default=3)
    ap.add_argument("--scale", type=float, default=1.0, help="multiply item targets")
    ap.add_argument("--target-kb", type=float, default=0, help="keep generating rounds until the corpus holds this many KB (UTF-8)")
    ap.add_argument("--merge", action="store_true", help="start from the existing corpus files and only add new, non-duplicate items")
    ap.add_argument("--max-rounds", type=int, default=40)
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    lock = threading.Lock()
    results = {k: [] for k in CATS}
    if a.merge:
        for k in CATS:
            f = OUT / f"{k}.json"
            if f.exists():
                results[k] = json.loads(f.read_text(encoding="utf-8"))
    SHARE = {"nurse_note": .32, "admin_note": .2, "patient_said": .2, "system_banner": .06, "decor_html": .22}  # of the target bytes
    size = lambda items: sum(len(x.encode("utf-8")) for x in items)
    norm = lambda s: re.sub(r"[\W_]+", "", s.lower())               # near-duplicates differ only in spacing/punctuation/case
    seen_norm = {k: {norm(x) for x in v} for k, v in results.items()}

    def job(cat, i):
        target, tmpl = CATS[cat]
        html = cat == "decor_html"
        prompt = (COMMON + tmpl.format(n=a.per_call) + " Separate items with a line containing only ---. "
                  "Output only the items." + (" Variation seed: %d." % i))
        try:
            items = parse(ask(a.url, a.model, prompt, 0.7 + 0.25 * ((i % 4) / 3), lock), html)
        except Exception as e:                                 # keep going; report at the end
            print(f"[{cat} #{i}] failed: {e}", file=sys.stderr)
            return
        with lock:
            new = []
            for x in items:
                n = norm(x)
                if n not in seen_norm[cat]:
                    seen_norm[cat].add(n); new.append(x)
            results[cat] += new
            print(f"[{cat}] +{len(new)}/{len(items)} -> {len(results[cat])} items, {size(results[cat])} B", flush=True)

    def save():
        for cat, items in results.items():
            (OUT / f"{cat}.json").write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")

    if a.target_kb:
        counter = [1000 * len(CATS)]                                 # variation seeds continue past any earlier run
        for rnd in range(a.max_rounds):
            need = {c: SHARE[c] * a.target_kb * 1024 - size(results[c]) for c in CATS}
            todo = [c for c, n in need.items() if n > 0]
            if not todo:
                break
            jobs = []
            for c in todo:                                           # ~1.2 KB per accepted item; ask for what is missing, in parallel
                per_item = max(size(results[c]) / max(len(results[c]), 1), 150)
                jobs += [(c, counter[0] + k) for k in range(min(12, int(need[c] / (per_item * a.per_call)) + 1))]
                counter[0] += 100
            print(f"round {rnd}: missing KB " + ", ".join(f"{c}={need[c] / 1024:.0f}" for c in todo), flush=True)
            with ThreadPoolExecutor(a.threads) as ex:
                list(ex.map(lambda j: job(*j), jobs))
            save()                                                   # progress survives an interrupted run
    else:
        jobs = []
        for cat, (target, _) in CATS.items():
            calls = int(-(-target * a.scale // a.per_call) * 1.4) + 1   # 40% slack for rejects
            jobs += [(cat, i) for i in range(calls)]
        with ThreadPoolExecutor(a.threads) as ex:
            list(ex.map(lambda j: job(*j), jobs))
    save()
    for cat, items in results.items():
        print(cat, len(items), size(items), "B")


if __name__ == "__main__":
    main()
