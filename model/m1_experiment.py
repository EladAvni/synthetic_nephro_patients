"""M1: model B. Semantic grouping and relevance of short free-text items (diagnoses, events) with a small multilingual embedder.
 - grouping: per patient, agglomerative clustering (cosine, average) with ONE distance threshold tuned on train sets; scored by pair-F1 / purity
   against the true group (ICD 3-digit root for diagnoses, event type for events); rules = lexicon match, unmatched = singleton.
 - relevance (renal/related/unrelated): zero-shot by similarity to K example phrases per label, then LR on frozen embeddings.
   The model may only COLLAPSE an item as 'unrelated' when confident; anything else stays shown. Missing a relevant item is the costly error.
usage: model/.venv312/bin/python model/m1_experiment.py <embedder> [--final]       embedder in {minilm, e5small}
Train/tune: dev101, dev303, lf7001, lf6161_train. Test: test202, val505, lf6161_test (+ paraphrase sets with --final, once)."""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from sklearn.cluster import AgglomerativeClustering
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold

ROOT = Path(__file__).resolve().parent
MODELS = {"minilm": ("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", "e8f8c211226b894fcb81acc59f3b34ba3efd5f42", ""),
          "e5small": ("intfloat/multilingual-e5-small", "614241f622f53c4eeff9890bdc4f31cfecc418b3", "query: ")}
TRAIN = ["dev101", "dev303", "lf7001", "lf6161_train"]
TEST = ["test202", "val505", "lf6161_test"]
REL = ["renal", "related", "unrelated"]


def load(name):
    p = ROOT / "data" / f"b_{name}.jsonl"
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


_ENC = {}


def embedder(key):
    if key not in _ENC:
        from sentence_transformers import SentenceTransformer
        repo, rev, _ = MODELS[key]
        snap = next((ROOT / "hf_cache" / ("models--" + repo.replace("/", "--")) / "snapshots").glob(rev))
        _ENC[key] = SentenceTransformer(str(snap), device="cpu", trust_remote_code=False)
    return _ENC[key]


def embed(key, texts):
    cache = ROOT / "data" / f"emb_{key}.json"
    c = json.loads(cache.read_text()) if cache.exists() else {}
    need = [t for t in dict.fromkeys(texts) if t not in c]
    if need:
        pre = MODELS[key][2]
        E = embedder(key).encode([pre + t for t in need], batch_size=64, normalize_embeddings=True, show_progress_bar=False)
        for t, e in zip(need, E): c[t] = [round(float(x), 5) for x in e]
        cache.write_text(json.dumps(c))
    return np.array([c[t] for t in texts], dtype=np.float32)


def root(r):
    return r["group"].split(".")[0] if r["kind"] == "dx" else r["group"]


def rules_root(r):
    g = r.get("rules_text_group")
    return None if g is None else (g.split(".")[0] if r["kind"] == "dx" else g)


# ---------------------------------------------------------------- grouping
def pair_counts(truth, pred):
    n = len(truth); tp = fp = fn = 0
    for i in range(n):
        for j in range(i + 1, n):
            a, b = truth[i] == truth[j], pred[i] == pred[j]
            tp += a and b; fp += (not a) and b; fn += a and (not b)
    return tp, fp, fn


def grouping_eval(rows, E, thr):
    """per patient and kind, items unique by text. returns dict method -> (tp, fp, fn)."""
    by = defaultdict(list)
    for i, r in enumerate(rows): by[(r["set"], r["pid"], r["kind"])].append(i)
    tot = {"model": [0, 0, 0], "rules": [0, 0, 0]}
    clusters_true = clusters_model = clusters_rules = n_items = 0
    for key, idx in by.items():
        seen, u = set(), []
        for i in idx:
            if rows[i]["text"] not in seen: seen.add(rows[i]["text"]); u.append(i)
        if len(u) < 2: continue
        truth = [root(rows[i]) for i in u]
        lab = AgglomerativeClustering(n_clusters=None, metric="cosine", linkage="average", distance_threshold=thr).fit_predict(E[u])
        rl = [rules_root(rows[i]) or f"single{k}" for k, i in enumerate(u)]
        for m, pr in (("model", list(lab)), ("rules", rl)):
            for k, v in enumerate(pair_counts(truth, pr)): tot[m][k] += v
        n_items += len(u); clusters_true += len(set(truth)); clusters_model += len(set(lab)); clusters_rules += len(set(rl))
    out = {}
    for m, (tp, fp, fn) in tot.items():
        p = tp / (tp + fp or 1); r = tp / (tp + fn or 1)
        out[m] = dict(pair_p=round(p, 4), pair_r=round(r, 4), pair_f1=round(2 * p * r / (p + r or 1), 4))
    out["clusters"] = dict(items=n_items, truth=clusters_true, model=clusters_model, rules=clusters_rules)
    return out


# ---------------------------------------------------------------- relevance
def rel_metrics(rows, collapsed, pred=None):
    """collapsed[i] True = the method files the item under 'general history'. pred = full 3-class label (optional)."""
    m = {"n": len(rows)}
    for lab in REL:
        sel = [i for i, r in enumerate(rows) if r["rel"] == lab]
        m[f"n_{lab}"] = len(sel)
        if lab == "unrelated": m["collapse_rate"] = round(sum(collapsed[i] for i in sel) / (len(sel) or 1), 4)
        else: m[f"recall_{lab}"] = round(sum(not collapsed[i] for i in sel) / (len(sel) or 1), 4); m[f"HIDDEN_{lab}"] = int(sum(collapsed[i] for i in sel))
    c = [i for i in range(len(rows)) if collapsed[i]]
    m["collapse_precision"] = round(sum(rows[i]["rel"] == "unrelated" for i in c) / (len(c) or 1), 4) if c else None
    if pred is not None: m["acc3"] = round(float(np.mean([pred[i] == r["rel"] for i, r in enumerate(rows)])), 4)
    return m


def prototypes(rows, E, k=5):
    protos = {}
    for kind in ("dx", "event"):
        for lab in REL:
            cnt = Counter(r["text"] for r in rows if r["kind"] == kind and r["rel"] == lab)
            top = [t for t, _ in cnt.most_common(k)]
            if top:
                idx = {r["text"]: i for i, r in enumerate(rows)}
                protos[(kind, lab)] = np.array([E[idx[t]] for t in top]), top
    return protos


def zero_shot_scores(rows, E, protos):
    S = np.zeros((len(rows), 3))
    for i, r in enumerate(rows):
        for j, lab in enumerate(REL):
            P = protos.get((r["kind"], lab))
            S[i, j] = -1 if P is None else float((P[0] @ E[i]).max())
    return S


def run(key, final):
    tr = [r for s in TRAIN for r in load(s)]
    Etr = embed(key, [r["text"] for r in tr])
    out = {"embedder": key, "repo": MODELS[key][0], "revision": MODELS[key][1]}
    # ---- grouping: tune the single threshold on train patients (pair-F1)
    best = max(((grouping_eval(tr, Etr, t)["model"]["pair_f1"], t) for t in np.arange(0.10, 0.60, 0.05)))
    thr = float(best[1]); out["group_threshold"] = round(thr, 2); out["group_train_f1"] = best[0]
    # ---- zero-shot relevance: prototypes from train; margin tuned so relevant recall on train >= 0.995 with max collapse
    protos = prototypes(tr, Etr, 5); out["prototypes"] = {f"{k[0]}:{k[1]}": v[1] for k, v in protos.items()}
    Str = zero_shot_scores(tr, Etr, protos)
    def zs_collapse(S, margin): return [bool(s.argmax() == 2 and s[2] - max(s[0], s[1]) >= margin) for s in S]
    zmargin = None
    for mg in [0.0, 0.02, 0.04, 0.06, 0.08, 0.1, 0.15, 0.2, 0.3]:
        c = zs_collapse(Str, mg); m = rel_metrics(tr, c)
        if m["recall_renal"] >= 0.995 and m["recall_related"] >= 0.995: zmargin = mg; break
    out["zeroshot_margin"] = zmargin if zmargin is not None else 9.9
    # ---- LR on frozen embeddings: OOF by phrase groups (unseen phrases), tau for collapse at relevant recall >= 0.995
    X = np.hstack([Etr, np.array([[r["kind"] == "dx"] for r in tr], dtype=np.float32)]); y = np.array([REL.index(r["rel"]) for r in tr])
    oof = np.zeros((len(tr), 3)); grp = np.array([r["text"] for r in tr])
    for a, b in GroupKFold(5).split(X, y, grp):
        oof[b] = LogisticRegression(C=4, max_iter=3000).fit(X[a], y[a]).predict_proba(X[b])
    tau = 1.01
    for t in [0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.98, 0.99, 0.995]:
        m = rel_metrics(tr, list(oof[:, 2] >= t))
        if m["recall_renal"] >= 0.995 and m["recall_related"] >= 0.995: tau = t; break
    out["lr_tau"] = tau
    out["train_oof_unseen_phrases"] = rel_metrics(tr, list(oof[:, 2] >= tau), [REL[i] for i in oof.argmax(1)])
    lr = LogisticRegression(C=4, max_iter=3000).fit(X, y)
    sets = TEST + (["para_original", "para_terse", "para_verbose", "para_codeswitch"] if final else [])
    out["sets"] = {}
    for s in sets:
        try: rows = load(s)
        except FileNotFoundError: continue
        E = embed(key, [r["text"] for r in rows])
        Xs = np.hstack([E, np.array([[r["kind"] == "dx"] for r in rows], dtype=np.float32)])
        P = lr.predict_proba(Xs); Sz = zero_shot_scores(rows, E, protos)
        res = {}
        res["grouping"] = grouping_eval(rows, E, thr)
        res["rules_lexicon_on_text"] = rel_metrics(rows, [r["rules_text"] == "unrelated" for r in rows], [r["rules_text"] or "-" for r in rows])
        dx = [r for r in rows if r["kind"] == "dx"]
        res["rules_icd_prefix_only(dx)"] = rel_metrics(dx, [r["rules_icd"] == "unrelated" for r in dx], [r["rules_icd"] for r in dx])
        res["zeroshot"] = rel_metrics(rows, zs_collapse(Sz, out["zeroshot_margin"]), [REL[i] for i in Sz.argmax(1)])
        res["lr_frozen"] = rel_metrics(rows, list(P[:, 2] >= tau), [REL[i] for i in P.argmax(1)])
        known = {r0["text"] for r0 in tr}
        nov = [i for i, r in enumerate(rows) if r["text"] not in known]
        sub = lambda idx: [rows[i] for i in idx]
        def on(idx):
            rr = sub(idx); cz = [zs_collapse(Sz[idx], out["zeroshot_margin"])[k] for k in range(len(idx))]
            return {"n": len(idx), "rules_lexicon_on_text": rel_metrics(rr, [r["rules_text"] == "unrelated" for r in rr], [r["rules_text"] or "-" for r in rr]),
                    "zeroshot": rel_metrics(rr, cz), "lr_frozen": rel_metrics(rr, list(P[idx, 2] >= tau), [REL[i] for i in P[idx].argmax(1)])}
        res["NOVEL_phrases_not_in_train"] = on(nov) if nov else {"n": 0}
        for kd in ("dx", "event"):
            res[f"kind_{kd}"] = on([i for i, r in enumerate(rows) if r["kind"] == kd])
        out["sets"][s] = res
    return out


if __name__ == "__main__":
    key = sys.argv[1]; final = "--final" in sys.argv
    o = run(key, final)
    (ROOT / f"results_m1_{key}{'_final' if final else ''}.json").write_text(json.dumps(o, indent=1, ensure_ascii=False))
    print(json.dumps({k: v for k, v in o.items() if k not in ("sets", "prototypes")}, indent=1))
    for s, r in o["sets"].items():
        print("\n==", s, "grouping", r["grouping"])
        for k in ("rules_lexicon_on_text", "rules_icd_prefix_only(dx)", "zeroshot", "lr_frozen"):
            print(" ", k, json.dumps(r[k]))
        nv = r["NOVEL_phrases_not_in_train"]; print("  NOVEL phrases n =", nv["n"])
        if nv["n"]:
            for k in ("rules_lexicon_on_text", "zeroshot", "lr_frozen"): print("    ", k, json.dumps(nv[k]))
        for kd in ("dx", "event"):
            print("  kind", kd, {k: {x: v[x] for x in ("n_renal", "recall_renal", "n_related", "recall_related", "collapse_rate", "collapse_precision")} for k, v in r["kind_" + kd].items() if k != "n"})
