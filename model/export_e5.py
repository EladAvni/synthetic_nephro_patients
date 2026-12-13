"""M3 export: multilingual-e5-small -> ONNX (mean pool + L2 norm in the graph), int8 dynamic quantization, and a vocabulary-pruned variant
(only specials + Hebrew / ASCII / digit / common-punctuation pieces). Pruning is rule-based, NOT fitted to any data; coverage is checked afterwards.
Never uses trust_remote_code. Pinned revision as in LICENSES.md.
usage: .venv312/bin/python model/export_e5.py"""
import json, re, sys, copy
from pathlib import Path
import numpy as np, torch
from transformers import AutoModel

ROOT = Path(__file__).resolve().parent
REV = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
SNAP = ROOT / "hf_cache/models--intfloat--multilingual-e5-small/snapshots" / REV
OUT = ROOT / "export" / "e5"; OUT.mkdir(parents=True, exist_ok=True)

def allowed_piece(p):
    s = p.replace("▁", "")
    if not s: return True
    return all(("֐" <= c <= "׿") or ("יִ" <= c <= "ﭏ") or (0x20 <= ord(c) < 0x7f) or c in "–—‘’“”°µ×≥≤±• " for c in s)

class Wrap(torch.nn.Module):
    def __init__(self, m): super().__init__(); self.m = m
    def forward(self, input_ids, attention_mask):
        h = self.m(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state
        a = attention_mask.unsqueeze(-1).to(h.dtype)
        e = (h * a).sum(1) / a.sum(1).clamp(min=1e-9)
        return torch.nn.functional.normalize(e, dim=-1)

def export(model, path):
    model.eval(); w = Wrap(model)
    ids = torch.tensor([[0, 5, 6, 7, 2], [0, 8, 9, 2, 1]]); am = torch.tensor([[1] * 5, [1, 1, 1, 1, 0]])
    torch.onnx.export(w, (ids, am), str(path), input_names=["input_ids", "attention_mask"], output_names=["embedding"],
                      dynamic_axes={"input_ids": {0: "b", 1: "t"}, "attention_mask": {0: "b", 1: "t"}, "embedding": {0: "b"}}, opset_version=17, dynamo=False)

def quant(src, dst):
    from onnxruntime.quantization import quantize_dynamic, QuantType
    quantize_dynamic(str(src), str(dst), weight_type=QuantType.QInt8)

def main():
    model = AutoModel.from_pretrained(str(SNAP), trust_remote_code=False)
    tok = json.loads((SNAP / "tokenizer.json").read_text(encoding="utf-8"))
    vocab = tok["model"]["vocab"]
    keep = [i for i, (p, _) in enumerate(vocab) if i <= 3 or allowed_piece(p)]
    keep_set = set(keep); mask_id = 250001
    if mask_id not in keep_set: keep.append(mask_id)
    keep = sorted(set(keep)); remap = {o: n for n, o in enumerate(keep)}
    print("vocab", len(vocab), "-> kept", len(keep))
    # --- full
    export(model, OUT / "e5_full_fp32.onnx"); quant(OUT / "e5_full_fp32.onnx", OUT / "e5_full_int8.onnx")
    # --- pruned
    pm = copy.deepcopy(model)
    emb = pm.embeddings.word_embeddings.weight.data[torch.tensor(keep)]
    pm.embeddings.word_embeddings = torch.nn.Embedding(len(keep), emb.shape[1], padding_idx=1); pm.embeddings.word_embeddings.weight.data = emb
    pm.config.vocab_size = len(keep)
    export(pm, OUT / "e5_pruned_fp32.onnx"); quant(OUT / "e5_pruned_fp32.onnx", OUT / "e5_pruned_int8.onnx")
    # pruned tokenizer.json: same normalizer/pre-tokenizer, filtered Unigram vocab, remapped ids
    t2 = copy.deepcopy(tok)
    t2["model"]["vocab"] = [vocab[o] for o in keep]
    t2["model"]["unk_id"] = remap[tok["model"]["unk_id"]]
    for a in t2["added_tokens"]: a["id"] = remap[a["id"]]
    for k, v in t2["post_processor"]["special_tokens"].items(): v["ids"] = [remap[i] for i in v["ids"]]
    (OUT / "tokenizer_full.json").write_text(json.dumps(tok, ensure_ascii=False))
    (OUT / "tokenizer_pruned.json").write_text(json.dumps(t2, ensure_ascii=False, separators=(",", ":")))
    (OUT / "keep_ids.json").write_text(json.dumps(keep))
    for f in sorted(OUT.iterdir()): print(f.name, round(f.stat().st_size / 1e6, 1), "MB")

if __name__ == "__main__":
    main()
