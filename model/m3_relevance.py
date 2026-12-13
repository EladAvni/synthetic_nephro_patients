"""M3: does int8 quantization / vocabulary pruning change the model-B results? Re-embeds every B item text with the ONNX variant
(onnxruntime CPU, same graph the browser runs), then runs the SAME m1_experiment protocol (train sets -> tau; test202 / val505 / lf6161_test).
No paraphrase sets, no gold. usage: .venv312/bin/python model/m3_relevance.py"""
import json, sys
from pathlib import Path
import numpy as np, onnxruntime as ort
from tokenizers import Tokenizer
import m1_experiment as M

EX = M.ROOT / "export" / "e5"
VARIANTS = {"onnx_full_fp32": ("e5_full_fp32.onnx", "tokenizer_full.json"), "onnx_full_int8": ("e5_full_int8.onnx", "tokenizer_full.json"),
            "onnx_pruned_int8": ("e5_pruned_int8.onnx", "tokenizer_pruned.json"),
            "core_pruned_int8": ("e5_core_int8.onnx", "tokenizer_pruned.json"), "core_full_int8": ("e5_core_int8.onnx", "tokenizer_full.json")}
CORE = {"core_pruned_int8": "pruned", "core_full_int8": "full"}
def _table(name):
    q = np.frombuffer((EX / f"embed_{name}.q8").read_bytes(), dtype=np.int8).reshape(-1, 384); sc = np.frombuffer((EX / f"embed_{name}.scale").read_bytes(), dtype=np.float32)
    return q, sc
_S = {}; _TAB = {}
def session(v):
    if v not in _S:
        f, tk = VARIANTS[v]; t = Tokenizer.from_file(str(EX / tk)); t.enable_truncation(128); t.enable_padding(pad_id=1, pad_token="<pad>")
        so = ort.SessionOptions(); so.intra_op_num_threads = 1
        _S[v] = (ort.InferenceSession(str(EX / f), so, providers=["CPUExecutionProvider"]), t)
    return _S[v]

def embed_variant(v, texts):
    cache = M.ROOT / "data" / f"emb_{v}.json"; c = json.loads(cache.read_text()) if cache.exists() else {}
    need = [t for t in dict.fromkeys(texts) if t not in c]
    if need:
        s, t = session(v)
        for i in range(0, len(need), 32):
            b = need[i:i + 32]; enc = t.encode_batch(["query: " + x for x in b])
            ids = np.array([e.ids for e in enc], dtype=np.int64); am = np.array([e.attention_mask for e in enc], dtype=np.int64)
            if v in CORE:
                q, sc = _TAB.setdefault(v, _table(CORE[v])); emb = q[ids].astype(np.float32) * sc[ids][..., None]
                E = s.run(None, {"inputs_embeds": emb, "attention_mask": am})[0]
            else: E = s.run(None, {"input_ids": ids, "attention_mask": am})[0]
            for x, e in zip(b, E): c[x] = [round(float(y), 5) for y in e]
        cache.write_text(json.dumps(c))
    return np.array([c[t] for t in texts], dtype=np.float32)

if __name__ == "__main__":
    allt = sorted({r["text"] for s in M.TRAIN + M.TEST for r in M.load(s)})
    ref = M.embed("e5small", allt)
    summary = {}
    for v in (sys.argv[1:] or VARIANTS):
        M.MODELS[v] = (M.MODELS["e5small"][0] + " [" + v + "]", M.MODELS["e5small"][1], "query: ")
        M.embed = lambda key, texts, _v=v: embed_variant(_v, texts)
        E = embed_variant(v, allt)
        cos = (E * ref).sum(1)
        # token coverage: share of data texts where the pruned tokenizer yields <unk> where the full one does not
        unk = None
        if v.endswith("pruned_int8"):
            tf = Tokenizer.from_file(str(EX / "tokenizer_full.json")); tp = Tokenizer.from_file(str(EX / "tokenizer_pruned.json"))
            unk = sum(1 for x in allt if tp.encode("query: " + x).ids.count(3) > tf.encode("query: " + x).ids.count(3))
        o = M.run(v, False)
        o["embedding_cosine_vs_sentence_transformers_fp32"] = dict(mean=round(float(cos.mean()), 5), min=round(float(cos.min()), 5), p01=round(float(np.percentile(cos, 1)), 5), n_texts=len(allt))
        if unk is not None: o["texts_with_new_unk_after_pruning"] = unk
        (M.ROOT / f"results_m3_relevance_{v}.json").write_text(json.dumps(o, indent=1, ensure_ascii=False))
        print("\n#####", v, "cos mean/min", o["embedding_cosine_vs_sentence_transformers_fp32"], "new-unk texts", unk, "tau", o["lr_tau"], "zs margin", o["zeroshot_margin"])
        for s, r in o["sets"].items():
            for k in ("rules_lexicon_on_text", "lr_frozen"):
                m = r[k]; print(f"  {s:12s} {k:22s} n={m['n']} HIDDEN renal {m['HIDDEN_renal']}/{m['n_renal']} related {m['HIDDEN_related']}/{m['n_related']} unrelated collapsed {m['collapse_rate']}")
            nv = r["NOVEL_phrases_not_in_train"]
            if nv["n"]: m = nv["lr_frozen"]; print(f"  {s:12s} NOVEL n={nv['n']} lr HIDDEN renal {m['HIDDEN_renal']}/{m['n_renal']} related {m['HIDDEN_related']}/{m['n_related']} collapsed {m['collapse_rate']}")
