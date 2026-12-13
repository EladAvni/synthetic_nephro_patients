"""Scores the relevance (renal / related / unrelated) decisions on a HAND-LABELED phrase file. Never creates labels.
usage: model/.venv312/bin/python model/gold_phrases/score_gold.py <gold.tsv> [--list]
Input (TSV, UTF-8, header required):  phrase <TAB> label [<TAB> kind] [<TAB> icd]
   label in {renal, related, unrelated};  kind in {dx, event} (default dx);  icd optional (needed for the ICD-prefix columns).
Methods compared (a method 'hides' an item when it files it under general history = decides 'unrelated'):
   rules_lexicon   lexicon on the phrase alone; a phrase the lexicon does not know stays SHOWN
   rules_row       the real extractor path: lexicon, else the ICD-prefix group (needs icd; without icd it equals rules_lexicon)
   rules_icd_only  ICD-prefix group only (needs icd; items without icd are skipped for this column and counted)
   e5_lr           multilingual-e5-small (int8 core + pruned vocab) embedding -> logistic regression trained on dev-seed synthetic data;
                   hides only when p(unrelated) >= tau (0.98, tuned out-of-fold on synthetic train sets)
Reported: relevant-hidden count (renal+related that are hidden = the costly error), % of unrelated collapsed. Nothing is written to disk
(no embedding cache) and nothing leaves this machine."""
import csv, json, subprocess, sys
from pathlib import Path
import numpy as np, onnxruntime as ort
from tokenizers import Tokenizer

HERE = Path(__file__).resolve().parent; M = HERE.parent
EX = M / "export" / "e5"; LRJ = M / "bench-extension" / "models" / "lr_relevance.json"
REL = ["renal", "related", "unrelated"]

def read_gold(path):
    rows = []
    with open(path, encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f, delimiter="\t")
        if not rd.fieldnames or "phrase" not in rd.fieldnames or "label" not in rd.fieldnames: sys.exit("header must contain: phrase<TAB>label[<TAB>kind][<TAB>icd]")
        for i, r in enumerate(rd, 2):
            ph, lab = (r["phrase"] or "").strip(), (r["label"] or "").strip().lower()
            if not ph and not lab: continue
            if not ph or lab not in REL: sys.exit(f"line {i}: bad row phrase={ph!r} label={lab!r} (label must be one of {REL})")
            kind = (r.get("kind") or "dx").strip().lower()
            if kind not in ("dx", "event"): sys.exit(f"line {i}: kind must be dx or event")
            rows.append(dict(phrase=ph, label=lab, kind=kind, icd=(r.get("icd") or "").strip() or None))
    seen = set(); dups = [r["phrase"] for r in rows if (r["phrase"], r["kind"]) in seen or seen.add((r["phrase"], r["kind"]))]
    if dups: print("WARNING duplicate phrases (counted twice):", dups[:5])
    return rows

def embed(texts):
    q = np.frombuffer((EX / "embed_pruned.q8").read_bytes(), dtype=np.int8).reshape(-1, 384); sc = np.frombuffer((EX / "embed_pruned.scale").read_bytes(), dtype=np.float32)
    t = Tokenizer.from_file(str(EX / "tokenizer_pruned.json")); t.enable_truncation(64); t.enable_padding(pad_id=1, pad_token="<pad>")
    so = ort.SessionOptions(); so.intra_op_num_threads = 1; s = ort.InferenceSession(str(EX / "e5_core_int8.onnx"), so, providers=["CPUExecutionProvider"])
    out = []
    for i in range(0, len(texts), 32):
        enc = t.encode_batch(["query: " + x for x in texts[i:i + 32]]); ids = np.array([e.ids for e in enc]); am = np.array([e.attention_mask for e in enc], dtype=np.int64)
        out.append(s.run(None, {"inputs_embeds": q[ids].astype(np.float32) * sc[ids][..., None], "attention_mask": am})[0])
    return np.vstack(out)

def lr_hidden(rows):
    lr = json.loads(LRJ.read_text()); W = np.array(lr["W"]); b = np.array(lr["b"])
    E = embed([r["phrase"] for r in rows]); X = np.hstack([E, np.array([[r["kind"] == "dx"] for r in rows], dtype=np.float32)])
    z = X @ W.T + b; z -= z.max(1, keepdims=True); p = np.exp(z); p /= p.sum(1, keepdims=True)
    return p[:, 2] >= lr["tau"], p

def summarize(rows, hidden, mask=None):
    idx = [i for i in range(len(rows)) if mask is None or mask[i]]
    res = {"n": len(idx)}
    for lab in REL:
        sel = [i for i in idx if rows[i]["label"] == lab]; res["n_" + lab] = len(sel)
        res["hidden_" + lab] = sum(bool(hidden[i]) for i in sel)
    rel = res["n_renal"] + res["n_related"]
    res["RELEVANT_HIDDEN"] = res["hidden_renal"] + res["hidden_related"]
    res["relevant_hidden_pct"] = round(100 * res["RELEVANT_HIDDEN"] / rel, 1) if rel else None
    res["unrelated_collapsed_pct"] = round(100 * res["hidden_unrelated"] / res["n_unrelated"], 1) if res["n_unrelated"] else None
    return res

def main():
    rows = read_gold(sys.argv[1])
    if not rows: sys.exit("no rows")
    tmp = Path(subprocess.check_output(["mktemp"]).decode().strip()); tmp.write_text(json.dumps([{k: r[k] for k in ("phrase", "kind", "icd")} for r in rows], ensure_ascii=False))
    try: rd = json.loads(subprocess.check_output(["node", str(HERE / "rules_decisions.mjs"), str(tmp)]))
    finally: tmp.unlink(missing_ok=True)
    hid = {"rules_lexicon": [d["lexicon"] == "unrelated" for d in rd], "rules_row": [d["row"] == "unrelated" for d in rd]}
    has_icd = [d["icd_only"] is not None for d in rd]; hid["rules_icd_only"] = [d["icd_only"] == "unrelated" for d in rd]
    h, p = lr_hidden(rows); hid["e5_lr"] = list(h)
    tab = {k: summarize(rows, v, has_icd if k == "rules_icd_only" else None) for k, v in hid.items()}
    n_known = [d["lexicon"] is not None for d in rd]
    print(f"phrases {len(rows)}: " + ", ".join(f"{l} {sum(r['label'] == l for r in rows)}" for l in REL) + f" | with icd: {sum(has_icd)} | known to the lexicon: {sum(n_known)}")
    print(f"{'method':16s} {'n':>5s} {'RELEVANT HIDDEN':>16s} {'(renal/related)':>16s} {'% relevant hidden':>18s} {'% unrelated collapsed':>22s}")
    for k, r in tab.items():
        print(f"{k:16s} {r['n']:5d} {r['RELEVANT_HIDDEN']:7d}/{r['n_renal'] + r['n_related']:<8d} {str(r['hidden_renal']) + '/' + str(r['hidden_related']):>16s} {str(r['relevant_hidden_pct']):>18s} {str(r['unrelated_collapsed_pct']):>22s}")
    if "--list" in sys.argv:
        for k, v in hid.items():
            bad = [r["phrase"] for r, x in zip(rows, v) if x and r["label"] != "unrelated"]
            print(f"\nHIDDEN relevant by {k} ({len(bad)}):"); [print("  ", x) for x in bad[:50]]
    out = M / "gold_phrases" / "last_scores.json"      # aggregate counts only, no phrases
    out.write_text(json.dumps(tab, indent=1)); print("\naggregate counts written to", out)

if __name__ == "__main__": main()
