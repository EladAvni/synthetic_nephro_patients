#!/usr/bin/env python3
"""Builds the one-shot PARAPHRASE test set (patients_paraphrase/).

Source: patients generated with a NEW seed (generate_patients.py --n 30 --seed 909 --variety). A local OpenAI-compatible
LLM (Qwen, mlx_lm.server) rewrites only the FREE-TEXT regions of each document, once per clinician style:
  nephrology_visit   the "דיון:" paragraphs (up to the first paragraph that holds a lab value / summary / recommendations)
  discharge_letter   the course paragraph ("מהלך:"), or the free lines of a short letter
  clinic_note, family_doctor_note, ed_note   the free lines between the header rule and the signature
Never touched: lab reports (tables), imaging reports, headers, diagnosis/medication tables, lab paragraphs, recommendations.

Rules enforced by code, not by trust in the model:
  * every number token of the region survives (same multiset);
  * every ground-truth span inside the region is re-located by exact string search; its text must occur the same number of times
    as before (so "exactly once" for a value that was unique), and spans that share a text must carry identical annotations,
    otherwise two of them could be swapped by a reordering;
  * a region that fails is retried (up to --attempts); a document with any failed region is DROPPED for that style;
  * after assembly every span is checked: new_text[start:end] == span["text"].

This script and its output are NOT to be imported by, run through, or tuned against the extractor. It is a one-shot test.
usage: python3 paraphrase/make_paraphrase.py --src DIR --out patients_paraphrase [--limit N]
"""
import argparse
import json
import random
import re
import sys
import threading
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

STYLES = {
    "terse": ("Terse, abbreviated, telegraphic. Short fragments, no filler words, standard medical shorthand "
              "(pt, c/o, s/p, f/u, w/u, stable, WNL, 'ללא שינוי'), dropped articles and connectors, like a doctor typing fast between patients."),
    "verbose": ("Verbose and formal. Complete, well-formed sentences, explanatory connectors, a careful senior-physician tone, "
                "expanding abbreviations into words where this does not change any number, date or unit."),
    "codeswitch": ("Hebrew grammar with heavy English: clinical terms, findings, drug classes and verbs in English inside Hebrew "
                   "sentences, the way Israeli residents actually write ('pt הופנה ל-f/u, no signs of overload')."),
}
NUM = re.compile(r"\d+(?:[.,]\d+)?")
NOT_REWRITTEN_HEAD = re.compile(r"^(?:אבחנה|אבחנות|סיבת אשפוז|שם יחידה|חתימה|המלצות|נרשם)")
lock = threading.Lock()


# ------------------------------------------------------------------ regions
def lines_with_offsets(text):
    out, pos = [], 0
    for ln in text.split("\n"):
        out.append((pos, pos + len(ln), ln))
        pos += len(ln) + 1
    return out


def free_text_regions(doc):
    """[(start, end)] char ranges of rewritable free text, end exclusive. Empty list = nothing to rewrite."""
    text, typ = doc["text"], doc["doc_type"]
    L = lines_with_offsets(text)
    rule = next((i for i, (_, _, l) in enumerate(L) if l.startswith("-----")), None)
    if rule is None or typ in ("lab_report", "imaging_report"):
        return []
    lab_starts = [s["start"] for s in doc["spans"] if s["label"] == "LAB_VALUE"]
    if typ == "nephrology_visit":
        di = next((i for i, (_, _, l) in enumerate(L) if l.strip() == "דיון:"), None)
        if di is None:
            return []
        first = last = None
        i = di + 1
        while i < len(L):
            a, b, l = L[i]
            if not l.strip():
                i += 1
                continue
            # a paragraph = consecutive non-empty lines
            j = i
            while j + 1 < len(L) and L[j + 1][2].strip():
                j += 1
            pa, pb = L[i][0], L[j][1]
            para = text[pa:pb]
            if (any(pa <= s < pb for s in lab_starts) or re.match(r"\s*(?:לסיכום|המלצות|בדיקות|Labs|מעבדה)", para)):
                break
            first = pa if first is None else first
            last = pb
            i = j + 1
        return [(first, last)] if first is not None else []
    if typ == "discharge_letter":
        for a, b, l in L[rule + 1:]:
            m = re.match(r"מהלך:\s*", l)
            if m:
                return [(a + m.end(), b)]
    # short letters / clinic, family-doctor, ED notes: the contiguous free lines between the rule and the signature
    free = [(a, b) for a, b, l in L[rule + 1:] if l.strip() and not NOT_REWRITTEN_HEAD.match(l.strip())]
    if not free:
        return []
    return [(free[0][0], free[-1][1])]


# ------------------------------------------------------------------ LLM
def ask(url, model, system, user, temperature, max_tokens):
    body = {"model": model, "max_tokens": max_tokens, "temperature": temperature, "top_p": 0.95, "min_p": 0.05,
            "chat_template_kwargs": {"enable_thinking": False},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    req = urllib.request.Request(url + "/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as r:
        return (json.load(r)["choices"][0]["message"]["content"] or "").strip()


def prompt_for(style, region_text, protected):
    system = ("You rewrite short fictional clinical free text (Hebrew/English) for a software test. You change ONLY the wording. "
              "You never add, remove or alter a fact. Output the rewritten text only: no preface, no quotes, no markdown, no list bullets.")
    user = (f"STYLE: {STYLES[style]}\n\nHARD RULES\n"
            "1. Keep EVERY number, date, unit and measurement exactly as written (same digits, same separators, same unit spelling).\n"
            "2. Do not add any number, date, drug, diagnosis, test result or event that is not in the original.\n"
            "3. These strings must appear in your output exactly as written, character for character, the same number of times:\n"
            + "\n".join(f"   - {p}" for p in protected) + "\n"
            "4. Keep the paragraph breaks (blank lines) of the original.\n5. The wording and sentence structure must change clearly in the requested style; do not copy sentences unchanged.\n\nTEXT TO REWRITE:\n" + region_text)
    return system, user


# ------------------------------------------------------------------ validation and span mapping
def occ(text, s):
    """Start offsets of s in text; a number must not be glued to other digits/decimals."""
    pat = re.escape(s)
    if s[:1].isdigit():
        pat = r"(?<![\d.,])" + pat
    if s[-1:].isdigit():
        pat += r"(?![\d]|[.,]\d)"
    return [m.start() for m in re.finditer(pat, text)]


def check_region(old, new, spans_in):
    """Returns (ok, reason, mapping) where mapping[i] = new offset (relative to region) of spans_in[i]."""
    if not new or len(new) < 0.3 * len(old) or len(new) > 4 * len(old) + 200:
        return False, "length", None
    if Counter(NUM.findall(old)) != Counter(NUM.findall(new)):
        return False, "numbers", None
    by_text = {}
    for i, s in enumerate(spans_in):
        by_text.setdefault(s["text"], []).append(i)
    mapping = {}
    for t, idxs in by_text.items():
        old_occ, new_occ = occ(old, t), occ(new, t)
        if len(old_occ) != len(new_occ):
            return False, f"count:{t}", None
        if len(idxs) > 1:
            keys = {json.dumps({k: v for k, v in spans_in[i].items() if k not in ("start", "end", "group")}, sort_keys=True) for i in idxs}
            if len(keys) > 1 or len(old_occ) != len(idxs):
                return False, f"ambiguous:{t}", None
        for i in idxs:
            rank = old_occ.index(spans_in[i]["start"] - 0) if (spans_in[i]["start"] - 0) in old_occ else None
            if rank is None:
                return False, f"unaligned:{t}", None
            mapping[i] = new_occ[rank]
    return True, "ok", mapping


def rewrite_doc(doc, style, args, rng_seed):
    regs = free_text_regions(doc)
    if not regs:
        return doc, "untouched"
    spans = doc["spans"]
    new_text, new_spans, cursor, delta_pieces = [], [dict(s) for s in spans], 0, []
    shifts = []                                    # (old_start, old_end, new_start) per region
    out, pos_new, pos_old = [], 0, 0
    placed = {}
    for (a, b) in regs:
        inside = [i for i, s in enumerate(spans) if a <= s["start"] and s["end"] <= b]
        straddle = [s for s in spans if (s["start"] < a < s["end"]) or (s["start"] < b < s["end"])]
        if straddle:
            return None, "span straddles region"
        old = doc["text"][a:b]
        sp_in = [{**spans[i], "start": spans[i]["start"] - a, "end": spans[i]["end"] - a} for i in inside]
        protected = list(dict.fromkeys(s["text"] for s in sp_in))
        reason, got = "never answered", None
        for attempt in range(args.attempts):
            system, user = prompt_for(style, old, protected)
            try:
                cand = ask(args.url, args.model, system, user, 0.5 + 0.2 * attempt, 1400)
            except Exception as e:                  # server hiccup: counts as a failed attempt
                reason = f"error:{e}"
                continue
            cand = re.sub(r"^```\w*\n|\n```$", "", cand).strip()
            ok, reason, mapping = check_region(old, cand, sp_in)
            with lock:
                STATS["attempts"] += 1
                STATS["fail_reasons"][reason.split(":")[0]] += 0 if ok else 1
            if ok:
                got = (cand, mapping)
                break
        if not got:
            return None, reason
        cand, mapping = got
        out.append(doc["text"][pos_old:a]); out.append(cand)
        for k, i in enumerate(inside):
            placed[i] = (len("".join(out)) - len(cand) + mapping[k])
        pos_old = b
        shifts.append((a, b, len("".join(out)) - len(cand), len(cand)))
    out.append(doc["text"][pos_old:])
    final = "".join(out)
    # offsets: spans outside regions shift by the net growth of all regions before them
    result = []
    for i, s in enumerate(spans):
        if i in placed:
            ns = placed[i]
        else:
            growth = sum(nlen - (b - a) for (a, b, ns_, nlen) in shifts if b <= s["start"])
            ns = s["start"] + growth
        n = dict(s)
        n["start"], n["end"] = ns, ns + (s["end"] - s["start"])
        if final[n["start"]:n["end"]] != s["text"]:
            return None, f"final check:{s['text']}"
        result.append(n)
    return {**doc, "text": final, "spans": result}, "rewritten"


STATS = {"attempts": 0, "fail_reasons": Counter()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--url", default="http://127.0.0.1:8080/v1")
    ap.add_argument("--model", default="mlx-community/Qwen4-35B-A3B-6bit-text")
    ap.add_argument("--attempts", type=int, default=3)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0, help="only the first N patients (smoke test)")
    ap.add_argument("--styles", default=",".join(STYLES))
    a = ap.parse_args()
    src, out = Path(a.src), Path(a.out)
    pids = sorted(p.name for p in src.iterdir() if re.fullmatch(r"P\d+", p.name))
    pids = pids[: a.limit] if a.limit else pids
    styles = a.styles.split(",")
    jobs, patients = [], {}
    for pid in pids:
        pj = json.loads((src / pid / "patient.json").read_text(encoding="utf-8"))
        patients[pid] = pj
        for d in pj["documents"]:
            for st in styles:
                jobs.append((pid, d, st))
    results = {}

    def run(job):
        pid, d, st = job
        new, why = rewrite_doc(d, st, a, 0)
        results[(pid, d["doc_id"], st)] = (new, why)

    with ThreadPoolExecutor(a.threads) as ex:
        done = 0
        for _ in ex.map(run, jobs):
            done += 1
            if done % 25 == 0:
                print(f"{done}/{len(jobs)} documents processed, {STATS['attempts']} model calls", file=sys.stderr, flush=True)

    # ---- write: original/ (control, untouched) and one tree per style
    def write_patient(root, pid, pj, docs):
        d = root / pid
        (d / "documents").mkdir(parents=True, exist_ok=True)
        (d / "patient.json").write_text(json.dumps({**pj, "documents": docs}, ensure_ascii=False, indent=1), encoding="utf-8")
        for doc in docs:
            (d / "documents" / f"{doc['date']}_{doc['doc_type']}_{doc['doc_id']}.txt").write_text(doc["text"], encoding="utf-8")

    log = []
    for pid, pj in patients.items():
        write_patient(out / "original", pid, pj, pj["documents"])
        for st in styles:
            kept = []
            for d in pj["documents"]:
                new, why = results[(pid, d["doc_id"], st)]
                kind = "no_free_text" if why == "untouched" else ("rewritten" if new else "dropped")
                log.append(dict(pid=pid, doc_id=d["doc_id"], doc_type=d["doc_type"], style=st, outcome=kind, reason=None if new else why))
                if new:
                    kept.append(new)
            write_patient(out / st, pid, pj, kept)
    (out / "paraphrase_log.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in log), encoding="utf-8")
    json.dump({"model": a.model, "attempts_per_region": a.attempts, "model_calls": STATS["attempts"],
               "failed_attempt_reasons": dict(STATS["fail_reasons"])}, open(out / "paraphrase_run.json", "w"), indent=1)
    print(json.dumps({"calls": STATS["attempts"], "fail": dict(STATS["fail_reasons"])}, ensure_ascii=False))


if __name__ == "__main__":
    main()
