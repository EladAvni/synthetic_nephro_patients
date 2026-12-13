// Drives the bench extension in real Chromium (Chrome for Testing) and measures at a given CPU throttle.
// usage: node model/bench_driver.mjs <role|e5-pruned|e5-full> <rate> [--tab]    -> prints one JSON line
// Fresh browser per run (clean RSS). Throttle = CDP Emulation.setCPUThrottlingRate on the offscreen document's own target.
// --tab runs the same page as a normal tab instead (fallback if the offscreen target cannot be throttled).
// Plain CDP over a WebSocket, no dependencies (Node >= 22).
import { spawn, execFileSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const [, , what, rateArg, ...flags] = process.argv; const rate = Number(rateArg || 1), TAB = flags.includes("--tab");
const here = path.dirname(fileURLToPath(import.meta.url)), ext = path.join(here, "bench-extension");
const exe = path.join(process.env.HOME, "Library/Caches/ms-playwright/chromium-1234/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing");
const udd = mkdtempSync(path.join(tmpdir(), "bench-")), port = 9300 + Math.floor(Math.random() * 500);
const proc = spawn(exe, ["--headless=new", `--remote-debugging-port=${port}`, `--user-data-dir=${udd}`, `--disable-extensions-except=${ext}`, `--load-extension=${ext}`,
  "--no-first-run", "--disable-background-networking", "--disable-sync", "--no-default-browser-check", "about:blank"], { stdio: "ignore" });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let wsUrl; for (let i = 0; i < 100 && !wsUrl; i++) { try { wsUrl = (await (await fetch(`http://127.0.0.1:${port}/json/version`)).json()).webSocketDebuggerUrl; } catch { await sleep(100); } }
const ws = new WebSocket(wsUrl); await new Promise((r) => (ws.onopen = r));
let id = 0; const pend = new Map();
ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id && pend.has(d.id)) { const [res, rej] = pend.get(d.id); pend.delete(d.id); d.error ? rej(new Error(d.error.message + " " + JSON.stringify(d.error))) : res(d.result); } };
const cdp = (method, params = {}, sessionId) => new Promise((res, rej) => { const i = ++id; pend.set(i, [res, rej]); ws.send(JSON.stringify({ id: i, method, params, sessionId })); });
const targets = async () => (await cdp("Target.getTargets")).targetInfos;
const attach = async (t) => (await cdp("Target.attachToTarget", { targetId: t.targetId, flatten: true })).sessionId;
let tgt = null, extId = null, swInfo = null, sw = null;
for (let i = 0; i < 100 && !sw; i++) { sw = (await targets()).find((x) => x.type === "service_worker" && x.url.endsWith("/sw.js")); if (!sw) await sleep(100); }
if (!sw) { console.error("extension did not load"); proc.kill(); process.exit(2); }
extId = new URL(sw.url).host;
const sws = await attach(sw);
swInfo = (await cdp("Runtime.evaluate", { expression: "self.ensureOffscreen()", awaitPromise: true, returnByValue: true }, sws)).result?.value;
if (TAB) { await cdp("Target.createTarget", { url: `chrome-extension://${extId}/offscreen.html` }); }
for (let i = 0; i < 100 && !tgt; i++) { tgt = (await targets()).find((x) => x.url.endsWith("/offscreen.html") && (TAB ? x.type === "page" : x.type !== "page")); if (!tgt) await sleep(100); }
if (!tgt) { console.error(swInfo, "no offscreen target", JSON.stringify(await targets())); proc.kill(); process.exit(2); }
const sid = await attach(tgt);
const send = (m, p) => cdp(m, p, sid);
const ev = async (expr) => { const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails).slice(0, 800)); return r.result.value; };
for (let i = 0; i < 100 && !(await ev("window.benchReady === true")); i++) await sleep(100);
// ---- RSS sampler over every Chromium process (SystemInfo.getProcessInfo gives pids; ps gives resident set size, MB)
const P = new Map(); let totBase = null, totPeak = 0, stop = false;   // pid -> {type, base, peak}
async function sample() { const info = (await cdp("SystemInfo.getProcessInfo")).processInfo; let total = 0;
  for (const p of info) { let rss = 0; try { rss = Number(execFileSync("ps", ["-o", "rss=", "-p", String(p.id)]).toString().trim()) / 1024; } catch { continue; }
    total += rss; if (p.type === "renderer" && rss > 200) (globalThis.SER ??= []).push(Math.round(rss)); const e = P.get(p.id) ?? { type: p.type, base: rss, peak: rss }; e.peak = Math.max(e.peak, rss); P.set(p.id, e); }
  totBase ??= total; totPeak = Math.max(totPeak, total); }
const loop = (async () => { while (!stop) { try { await sample(); } catch {} await sleep(100); } })();
await send("Emulation.setCPUThrottlingRate", { rate });
const env = await ev("window.bench.env()");
if (what === "stages") { const out = []; for (const st of ["idle", "fetch_core", "create_session", "fetch_tables", "first_inference", "many_inferences"]) {
    if (st !== "idle") await ev(`window.bench.stage('${st}', ${flags.includes('--lowmem')})`); await sleep(500); const r = [...P.values()].filter((e) => e.type === "renderer").sort((x, y) => y.peak - x.peak)[0]; out.push(`${st}: peak ${Math.round(r.peak)} MB`); }
  console.log(out.join(" | ")); stop = true; await loop; ws.close(); proc.kill(); process.exit(0); }
const t0 = Date.now();
const LOW = flags.includes("--lowmem");
const call = what === "role" ? "window.bench.role()" : `window.bench.e5('${what === "e5-pruned" ? "pruned" : "full"}', { lowMem: ${LOW} })`;
const res = await ev(call);
await ev("window.bench.sleep(400)");
stop = true; await loop;
const rend = [...P.values()].filter((e) => e.type === "renderer").sort((x, y) => (y.peak - y.base) - (x.peak - x.base))[0] ?? { base: 0, peak: 0 };
let parity_max_abs_diff = null, parity_min_cosine = null;
if (res.parity) { const { readFileSync } = await import("node:fs"); const ref = JSON.parse(readFileSync(path.join(here, "export/e5/core_parity.json"))); parity_max_abs_diff = 0;
  for (const [t, v] of Object.entries(res.parity)) for (let i = 0; i < 384; i++) parity_max_abs_diff = Math.max(parity_max_abs_diff, Math.abs(v[i] - ref[t][i]));
  let mc = 1; for (const [t, v] of Object.entries(res.parity)) { let d = 0; for (let i = 0; i < 384; i++) d += v[i] * ref[t][i]; mc = Math.min(mc, d); } parity_min_cosine = mc; delete res.parity; }
if (process.env.SERIES) console.error("series", globalThis.SER?.join(" "));
console.log(JSON.stringify({ parity_max_abs_diff, parity_min_cosine, throttle: rate, where: TAB ? "tab" : "offscreen", ...res, wall_ms: Date.now() - t0,
  rss_mb: { extension_renderer_base: Math.round(rend.base), extension_renderer_peak: Math.round(rend.peak), extension_renderer_delta: Math.round(rend.peak - rend.base),
            all_processes_base: Math.round(totBase), all_processes_peak: Math.round(totPeak), all_processes_delta: Math.round(totPeak - totBase) }, env }));
ws.close(); proc.kill(); await sleep(300); rmSync(udd, { recursive: true, force: true });
