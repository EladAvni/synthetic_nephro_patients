// MV3 offscreen document: model bench. Driven from outside via window.bench.* (see ../bench_driver.mjs). Synthetic inputs only.
import * as ort from "./vendor/ort.wasm.min.mjs";
import { Tokenizer } from "./vendor/tokenizers.min.mjs";
import { makeRole } from "./role.js";

ort.env.wasm.numThreads = 1;          // old hospital PC: assume 1 usable core; no SharedArrayBuffer / workers needed
ort.env.wasm.proxy = false;
ort.env.wasm.wasmPaths = chrome.runtime.getURL("vendor/");
const U = (p) => chrome.runtime.getURL(p);
const now = () => performance.now();
const med = (a) => { const s = [...a].sort((x, y) => x - y); return s[Math.floor(s.length / 2)]; };
const pct = (a, p) => { const s = [...a].sort((x, y) => x - y); return s[Math.min(s.length - 1, Math.floor(p * s.length))]; };
const heapMB = () => (performance.memory ? Math.round(performance.memory.usedJSHeapSize / 1e6) : null);
let SYN = null;
const syn = async () => (SYN ??= await (await fetch(U("synthetic_bench.json"))).json());
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function benchRole(opts = {}) {
  const S = await syn(), t0 = now();
  const model = await (await fetch(U("models/role_classical.json"))).json();
  const R = makeRole(model), t1 = now();
  const items = S.role_items;
  R.classify(items[0]);                                   // warm-up
  const per = items.map((it) => { const a = now(); R.classify(it); return now() - a; });
  const patient = (n) => { const out = []; for (let rep = 0; rep < 20; rep++) { const a = now(); for (let i = 0; i < n; i++) R.classify(items[(rep * 7 + i) % items.length]); out.push(now() - a); } return out; };
  const P = {}; for (const [k, n] of [["p50", S.patient_sizes.a_p50], ["p95", S.patient_sizes.a_p95], ["max", S.patient_sizes.a_max]]) { const t = patient(n); P[k] = { items: n, median_ms: +med(t).toFixed(2), max_ms: +Math.max(...t).toFixed(2) }; }
  return { model: "role_classical", load_ms: Math.round(t1 - t0), per_item_ms: { median: +med(per).toFixed(3), p95: +pct(per, 0.95).toFixed(3) }, per_patient: P, js_heap_mb: heapMB() };
}

async function benchE5(variant, opts = {}) {
  // variant: "pruned" | "full". Core transformer (int8 MatMul ONNX, inputs_embeds) + int8 per-row embedding table looked up in JS.
  const S = await syn(), ph = S.phrases, t0 = now();
  const tk = variant === "pruned" ? "tokenizer_pruned.json" : "tokenizer_full.json";
  let [buf, tj, tc, lr, q8, sc] = await Promise.all([fetch(U("models/e5_core_int8.onnx")).then((r) => r.arrayBuffer()), fetch(U("models/" + tk)).then((r) => r.json()),
    fetch(U("models/tokenizer_config.json")).then((r) => r.json()), fetch(U("models/lr_relevance.json")).then((r) => r.json()),
    fetch(U(`models/embed_${variant}.q8`)).then((r) => r.arrayBuffer()), fetch(U(`models/embed_${variant}.scale`)).then((r) => r.arrayBuffer())]);
  const Q = new Int8Array(q8), SC = new Float32Array(sc), nbytes = buf.byteLength + q8.byteLength + sc.byteLength;
  const t1 = now(), tok = new Tokenizer(tj, tc), t2 = now();
  const low = !!opts.lowMem;
  const sess = await ort.InferenceSession.create(new Uint8Array(buf), low ? { executionProviders: ["wasm"], graphOptimizationLevel: "basic", enableCpuMemArena: false, enableMemPattern: false } : { executionProviders: ["wasm"], graphOptimizationLevel: "all" });
  buf = null; q8 = null; sc = null; const t3 = now();
  async function embed(text) {
    const enc = tok.encode("query: " + text), ids = Array.from(enc.ids, Number).slice(0, 64), n = ids.length, x = new Float32Array(n * 384);
    for (let i = 0; i < n; i++) { const o = ids[i] * 384, s = SC[ids[i]]; for (let j = 0; j < 384; j++) x[i * 384 + j] = Q[o + j] * s; }
    const out = await sess.run({ inputs_embeds: new ort.Tensor("float32", x, [1, n, 384]), attention_mask: new ort.Tensor("int64", new BigInt64Array(n).fill(1n), [1, n]) });
    const e = Float32Array.from(out.embedding.data); out.embedding.dispose?.(); return e;
  }
  function relevance(e, isDx) {                          // LR on [embedding, isDx]; collapse only when p(unrelated) >= tau
    const z = lr.W.map((w, c) => { let s = lr.b[c]; for (let i = 0; i < 384; i++) s += w[i] * e[i]; return s + w[384] * (isDx ? 1 : 0); });
    const m = Math.max(...z), ex = z.map((v) => Math.exp(v - m)), sum = ex.reduce((a, b) => a + b, 0), p = ex.map((v) => v / sum);
    return { p, collapse: p[2] >= lr.tau };
  }
  const a0 = now(); const e0 = await embed(ph[0]); relevance(e0, true); const warm = now() - a0;     // first inference (includes WASM warm-up)
  const parity = {}; for (const t of ph.slice(0, 5)) parity[t] = Array.from(await embed(t));
  const per = [];
  for (let i = 1; i <= 100; i++) { const a = now(); relevance(await embed(ph[i % ph.length]), i % 2 === 0); per.push(now() - a); }
  const patient = async (n) => { const out = []; for (let rep = 0; rep < 5; rep++) { const a = now(); for (let i = 0; i < n; i++) relevance(await embed(ph[(rep * 11 + i) % ph.length]), i % 2 === 0); out.push(now() - a); } return out; };
  const P = {}; for (const [k, n] of [["p50", S.patient_sizes.b_p50], ["p95", S.patient_sizes.b_p95], ["max", S.patient_sizes.b_max]]) { const t = await patient(n); P[k] = { phrases: n, median_ms: Math.round(med(t)), max_ms: Math.round(Math.max(...t)) }; }
  return { model: "e5_small_int8_core_" + variant, model_bytes: nbytes, low_mem: low, fetch_ms: Math.round(t1 - t0), tokenizer_ms: Math.round(t2 - t1), session_create_ms: Math.round(t3 - t2),
    load_total_ms: Math.round(t3 - t0), first_inference_ms: Math.round(warm), per_item_ms: { median: +med(per).toFixed(1), p95: +pct(per, 0.95).toFixed(1) }, per_patient: P, js_heap_mb: heapMB(), parity };
}

const ST = {};
async function stage(name, low = false) {   // memory decomposition: one load step at a time; driver samples RSS between calls
  const U8 = (f) => fetch(U("models/" + f)).then((r) => r.arrayBuffer());
  if (name === "fetch_core") ST.core = await U8("e5_core_int8.onnx");
  if (name === "create_session") { ST.sess = await ort.InferenceSession.create(new Uint8Array(ST.core), low ? { executionProviders: ["wasm"], graphOptimizationLevel: "basic", enableCpuMemArena: false, enableMemPattern: false } : { executionProviders: ["wasm"], graphOptimizationLevel: "all" }); ST.core = null; }
  if (name === "fetch_tables") { ST.q = new Int8Array(await U8("embed_pruned.q8")); ST.sc = new Float32Array(await U8("embed_pruned.scale")); }
  if (name === "first_inference") { const n = 8; await ST.sess.run({ inputs_embeds: new ort.Tensor("float32", new Float32Array(n * 384), [1, n, 384]), attention_mask: new ort.Tensor("int64", new BigInt64Array(n).fill(1n), [1, n]) }); }
  if (name === "many_inferences") for (let i = 0; i < 300; i++) { const n = 8 + (i % 10); const o = await ST.sess.run({ inputs_embeds: new ort.Tensor("float32", new Float32Array(n * 384), [1, n, 384]), attention_mask: new ort.Tensor("int64", new BigInt64Array(n).fill(1n), [1, n]) }); o.embedding.dispose?.(); }
  return name;
}
window.bench = {
  stage,
  env: () => ({ ua: navigator.userAgent, cores: navigator.hardwareConcurrency, crossOriginIsolated, ort: ort.env.versions?.web ?? null, threads: ort.env.wasm.numThreads, deviceMemoryGB: navigator.deviceMemory ?? null }),
  role: benchRole, e5: benchE5, sleep,
};
window.benchReady = true;
