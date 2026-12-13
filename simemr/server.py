#!/usr/bin/env python3
"""SimEMR: a simulated legacy hospital record system (fictional data only).

python3 simemr/server.py --patients patients --skin A --level 2 --seed 1 [--eval]
"""
import argparse
import json
import os
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

sys.path.insert(0, str(Path(__file__).parent))
import scan
import mess  # noqa: F401  (registers corpus loader)
import skin_a, skin_b, skin_c
from common import Config, Ctx, Session, H, E, sim_js, resp
from data import load_patients

SKINS = {"a": skin_a, "b": skin_b, "c": skin_c}
SESSIONS, LOCK = {}, threading.Lock()
PNG_CACHE = {}


def redirect(url):
    return resp("", 302, headers={"Location": url})


def login_page(next_url, err=""):
    return resp(f"""<!DOCTYPE html><html dir="rtl" lang="he"><head><meta charset="utf-8"><title>כניסה למערכת</title>
<style>body{{font-family:Tahoma,Arial;background:#dde3ea}}form{{width:300px;margin:90px auto;background:#fff;padding:20px;border:1px solid #889}}
input{{display:block;width:100%;margin:6px 0 12px;box-sizing:border-box}}.e{{color:#a00}}small{{color:#666}}</style></head><body>
<form method="post" action="/login"><h3>SimEMR – כניסה</h3><div class="e">{E(err)}</div>
<input type="hidden" name="next" value="{E(next_url)}">
<label>שם משתמש</label><input name="user" autocomplete="off"><label>סיסמה</label><input name="pass" type="password">
<button type="submit">כניסה</button><br><small>משתמש בדיקה: demo / demo (נתונים פיקטיביים בלבד)</small></form></body></html>""")


class Handler(BaseHTTPRequestHandler):
    cfg: Config = None
    protocol_version = "HTTP/1.0"

    def log_message(self, *a):
        pass

    def do_GET(self):
        self.handle_any("GET")

    def do_POST(self):
        self.handle_any("POST")

    def session(self):
        c = SimpleCookie(self.headers.get("Cookie", ""))
        sid = c["SIMSESS"].value if "SIMSESS" in c else None
        with LOCK:
            s = SESSIONS.get(sid) if sid else None
            if not s:
                sid = uuid.uuid4().hex[:16]
                s = SESSIONS[sid] = Session(sid, self.cfg)
        return s

    def handle_any(self, method):
        t0 = time.time()
        cfg = self.cfg
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query, keep_blank_values=True).items()}
        form = {}
        if method == "POST":
            n = int(self.headers.get("Content-Length") or 0)
            form = {k: v[0] for k, v in parse_qs(self.rfile.read(n).decode("utf-8", "replace")).items()}
        sess = self.session()
        ctx = Ctx(cfg, sess, method, u.path, q, form, self.headers)
        path = u.path
        kind = ("asset" if path.startswith("/static") else "img" if path.startswith("/img/")
                else "xhr" if ctx.xhr or "/x/" in path else "page")
        try:
            r = self.route(ctx, path, kind, u)
        except Exception as ex:                                   # pragma: no cover
            import traceback
            traceback.print_exc()
            r = resp(f"<h1>שגיאת שרת</h1><pre>{E(repr(ex))}</pre>", 500)
        status, ctype, body, headers = r
        try:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Set-Cookie", f"SIMSESS={sess.sid}; Path=/; HttpOnly; SameSite=Lax")
            for k, v in headers.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass
        self.log(ctx, kind, status, (time.time() - t0) * 1000)

    def log(self, ctx, kind, status, ms):
        cfg = self.cfg
        if kind == "asset" or ctx.path.startswith("/__"):
            return
        rec = dict(t=round(time.time(), 3), sid=ctx.sess.sid, pid=ctx.pid, kind=kind, method=ctx.method,
                   path=ctx.path, query=ctx.q, status=status, ms=round(ms))
        os.makedirs(cfg.logdir, exist_ok=True)
        with LOCK:
            with open(Path(cfg.logdir) / f"{ctx.sess.sid}.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if ctx.pid:
                st = cfg.stats.setdefault(ctx.pid, dict(requests=0, pages=0, xhr=0, imgs=0, sessions=set()))
                st["requests"] += 1
                st[{"page": "pages", "xhr": "xhr", "img": "imgs"}[kind]] += 1
                st["sessions"].add(ctx.sess.sid)

    def route(self, ctx, path, kind, u):
        cfg = self.cfg
        if path == "/static/sim.js":
            return resp(sim_js(), ctype="application/javascript; charset=utf-8")
        if path == "/login":
            if ctx.method == "POST":
                if ctx.form.get("user") == "demo" and ctx.form.get("pass") == "demo":
                    ctx.sess.logged_in, ctx.sess.last = True, time.time()
                    nxt = ctx.form.get("next") or "/"
                    return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else "/")
                return login_page(ctx.form.get("next", "/"), "שם משתמש או סיסמה שגויים")
            return login_page(ctx.get("next", "/"))
        if path.startswith("/__eval/"):
            p = cfg.patients.get(path.split("/")[2])
            if not cfg.eval or not p:
                return resp("not found", 404, "text/plain")
            return resp(json.dumps(dict(patient=p.info, ground_truth=p.gt, spans=p.spans), ensure_ascii=False),
                        ctype="application/json; charset=utf-8")
        if path == "/__debug/stats":
            if not cfg.eval:
                return resp("not found", 404, "text/plain")
            out = {}
            for pid, p in cfg.patients.items():
                st = cfg.stats.get(pid, {})
                out[pid] = dict(documents=len(p.docs), lab_rows_displayed=len(p.labs),
                                lab_values_ground_truth=len(p.gt["labs"]),
                                requests=st.get("requests", 0), pages=st.get("pages", 0),
                                xhr=st.get("xhr", 0), imgs=st.get("imgs", 0),
                                sessions=len(st.get("sessions", ())))
            return resp(json.dumps(dict(level=cfg.level, skin=cfg.skin, patients=out), ensure_ascii=False, indent=1),
                        ctype="application/json; charset=utf-8")

        # ---- session timeout / login wall + latency (level >= 3) ----
        sess = ctx.sess
        if cfg.level >= 3:
            now = time.time()
            if sess.logged_in and now - sess.last > cfg.idle_timeout:
                sess.logged_in = False
            if not sess.logged_in:
                if kind in ("xhr", "img"):
                    return resp(json.dumps(dict(error="session_timeout", login="/login")), 401,
                                "application/json")
                return redirect("/login?next=" + quote(ctx.path + ("?" + u.query if u.query else "")))
            sess.last = now
            ms = 200 + H(cfg.seed, ctx.method, self.path) % 1301     # same seed + URL -> same delay
            time.sleep(ms * cfg.latency_scale / 1000)

        if path == "/":
            return redirect(f"/{cfg.skin.lower()}/")
        if path.startswith("/img/"):
            doc = sess.resolve(path[5:].split(".")[0], "img")
            if not doc:
                return resp("not found", 404, "text/plain")
            pid = doc.split("-")[0]
            ctx.pid = pid
            if not scan.available():
                return resp("Pillow missing", 500, "text/plain")
            key = (cfg.seed, doc)
            if key not in PNG_CACHE:
                PNG_CACHE[key] = scan.render(cfg.patients[pid].by_id[doc]["text"], H(cfg.seed, doc))
            return resp(PNG_CACHE[key], ctype="image/png")
        mod = SKINS.get(path[1:2]) if path[2:3] in ("/", "") else None
        if mod:
            r = mod.handle(ctx)
            if r:
                return r
        return resp("<h1>404</h1>", 404)


def main():
    ap = argparse.ArgumentParser(description="SimEMR: simulated legacy hospital EMR (fictional data)")
    ap.add_argument("--patients", default="patients")
    ap.add_argument("--skin", default="A", choices=list("ABCabc"))
    ap.add_argument("--level", type=int, default=2, choices=range(5))
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--eval", action="store_true", help="enable /__eval/<PID> and /__debug/stats")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--logdir", default="logs")
    ap.add_argument("--latency-scale", type=float, default=1.0, help="multiply level-3 latency (0 disables)")
    ap.add_argument("--mess", type=int, default=0, choices=range(4),
                    help="0 clean, 1 free text + banners, 2 messy per-record markup, 3 hostile widgets (cumulative)")
    ap.add_argument("--idle-timeout", type=float, default=600, help="seconds (level>=3)")
    a = ap.parse_args()
    pats = load_patients(a.patients)
    if a.level >= 4 and not scan.available():
        print("WARNING: Pillow not installed - image-only documents will fail (pip install pillow)", file=sys.stderr)
    cfg = Config(patients=pats, skin=a.skin.upper(), level=a.level, seed=a.seed, eval=a.eval,
                 logdir=a.logdir, latency_scale=a.latency_scale, idle_timeout=a.idle_timeout, mess=a.mess)
    Handler.cfg = cfg
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    srv.daemon_threads = True
    print(f"SimEMR skin={cfg.skin} level={cfg.level} mess={cfg.mess} seed={cfg.seed} patients={len(pats)} "
          f"eval={cfg.eval} -> http://{a.host}:{a.port}/", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
