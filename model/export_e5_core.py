"""M3b: split e5-small into (a) a transformer core ONNX taking inputs_embeds (int8 MatMul) and (b) int8 per-row embedding tables read by JS.
Why: in the all-in-one int8 graph, onnxruntime dequantizes the whole embedding table to fp32 at load (about 135 MB pruned, 384 MB full).
usage: .venv312/bin/python model/export_e5_core.py"""
import json, numpy as np, torch
from transformers import AutoModel
from onnxruntime.quantization import quantize_dynamic, QuantType
from export_e5 import SNAP, OUT

model = AutoModel.from_pretrained(str(SNAP), trust_remote_code=False).eval()
class Core(torch.nn.Module):
    def __init__(s, m): super().__init__(); s.m = m
    def forward(s, inputs_embeds, attention_mask):
        h = s.m(inputs_embeds=inputs_embeds, attention_mask=attention_mask).last_hidden_state
        a = attention_mask.unsqueeze(-1).to(h.dtype); e = (h * a).sum(1) / a.sum(1).clamp(min=1e-9)
        return torch.nn.functional.normalize(e, dim=-1)
x = torch.randn(2, 5, 384); am = torch.tensor([[1] * 5, [1, 1, 1, 1, 0]])
torch.onnx.export(Core(model), (x, am), str(OUT / "e5_core_fp32.onnx"), input_names=["inputs_embeds", "attention_mask"], output_names=["embedding"],
                  dynamic_axes={"inputs_embeds": {0: "b", 1: "t"}, "attention_mask": {0: "b", 1: "t"}, "embedding": {0: "b"}}, opset_version=17, dynamo=False)
quantize_dynamic(str(OUT / "e5_core_fp32.onnx"), str(OUT / "e5_core_int8.onnx"), weight_type=QuantType.QInt8)
W = model.embeddings.word_embeddings.weight.detach().numpy()
keep = json.loads((OUT / "keep_ids.json").read_text())
def table(rows, name):
    M = W[rows]; sc = np.abs(M).max(1) / 127.0; sc[sc == 0] = 1.0
    q = np.clip(np.round(M / sc[:, None]), -127, 127).astype(np.int8)
    (OUT / f"embed_{name}.q8").write_bytes(q.tobytes()); (OUT / f"embed_{name}.scale").write_bytes(sc.astype(np.float32).tobytes())
    print(name, q.shape, round((q.nbytes + sc.nbytes) / 1e6, 1), "MB")
table(keep, "pruned"); table(list(range(W.shape[0])), "full")
for f in ("e5_core_int8.onnx",): print(f, round((OUT / f).stat().st_size / 1e6, 1), "MB")
