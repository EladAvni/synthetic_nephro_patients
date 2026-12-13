# Models used (pinned). No `trust_remote_code`. Files loaded from `model/hf_cache/` (downloaded once, safetensors + tokenizer only)

| Model | Exact revision (Hugging Face commit) | License | Params | Used for |
|---|---|---|---|---|
| `dicta-il/dictabert-tiny` | `2034285c0ae100faf8ccc4beb7314bc273f3cb05` | CC-BY-4.0 (attribution required) | 44.8M (4.8M without embeddings) | M2 transformer role classifier. **Dropped**: no gain over the classical model |
| `intfloat/multilingual-e5-small` | `614241f622f53c4eeff9890bdc4f31cfecc418b3` | MIT | 117.7M | M1 embeddings for model B |
| `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | `e8f8c211226b894fcb81acc59f3b34ba3efd5f42` | Apache-2.0 | 117.7M | M1 embeddings for model B (weaker than e5-small) |

Classical role classifier: scikit-learn logistic regression, trained here; no third-party weights.

Training-side libraries (not shipped to the browser): scikit-learn (BSD-3), numpy (BSD-3), scipy (BSD-3), torch (BSD-3), transformers (Apache-2.0), sentence-transformers (Apache-2.0), huggingface_hub (Apache-2.0), onnx / onnxruntime (Apache-2.0 / MIT).
The licenses above are the tags Hugging Face reported for each pinned repository on 2026-12-09; the license files were not independently re-read from the repos.

## Bench / runtime components (M3)

| component | pinned version | license | where |
|---|---|---|---|
| onnxruntime-web (WASM files copied from npm `dist/`) | 1.31.1 | MIT | `bench-extension/vendor/` |
| @huggingface/tokenizers (pure JS tokenizer) | 0.2.0 | Apache-2.0 | `bench-extension/vendor/tokenizers.min.mjs` |
| onnxruntime (Python, export + quantization only) | 1.32.0 | MIT | `.venv312` |
| Chromium used by the bench driver | Playwright build 1234 | BSD-3 | `~/Library/Caches/ms-playwright` |

Derived model files (`export/`, `bench-extension/models/`): multilingual-e5-small converted to ONNX, dynamic int8 quantized, and a vocabulary-pruned copy; same MIT license and revision as the source (see above). Classical role model: trained by us on synthetic data only.
