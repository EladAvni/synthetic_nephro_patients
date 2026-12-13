"""Shared machinery: config, sessions, difficulty-level helpers, view helpers."""
import base64
import hashlib
import html
import random
import re
import time
from dataclasses import dataclass, field

from data import SECTIONS, TYPE_HE, fmt_date

E = html.escape
PAGE = 10          # list page size (levels >= 2)
LONG = 900         # letters longer than this are collapsed (levels >= 2)
# multi-page ("long-form") letters carry a form feed between printed pages; every page repeats the header strip
# and ends with a footer. They are shown page by page with this rule; from level 2 only page 1 is visible.
PAGE_BREAK = "\n" + "─" * 18 + " מעבר עמוד " + "─" * 18 + "\n"
RANGES = [("3m", "3 חודשים אחרונים", 92), ("12m", "שנה אחרונה", 366), ("all", "הכל", None)]


def H(*a):
    return int(hashlib.sha1("|".join(map(str, a)).encode()).hexdigest()[:12], 16)


@dataclass
class Config:
    patients: dict
    skin: str = "A"
    level: int = 2
    seed: int = 1
    eval: bool = False
    logdir: str = "logs"
    latency_scale: float = 1.0
    idle_timeout: float = 600.0
    mess: int = 0
    stats: dict = field(default_factory=dict)   # pid -> counters (for /__debug/stats)


class Session:
    def __init__(self, sid, cfg):
        self.sid, self.cfg = sid, cfg
        self.created = self.last = time.time()
        self.logged_in = cfg.level < 3
        self.rev = {}            # token -> (kind, value)

    def mint(self, kind, val):
        tok = hashlib.sha1(f"{self.cfg.seed}|{self.sid}|{kind}|{val}".encode()).hexdigest()[:14]
        self.rev[tok] = (kind, val)
        return tok

    def resolve(self, tok, kind):
        v = self.rev.get(tok)
        return v[1] if v and v[0] == kind else None


class Ctx:
    """Per-request context handed to skins."""

    def __init__(self, cfg, sess, method, path, q, form, headers):
        self.cfg, self.sess, self.method, self.path = cfg, sess, method, path
        self.q, self.form, self.headers = q, form, headers
        self.level, self.seed, self.mess = cfg.level, cfg.seed, cfg.mess
        self.pid = None
        self.xhr = headers.get("X-Requested-With") == "XMLHttpRequest"

    def get(self, k, d=""):
        return self.q.get(k, d)

    def U(self, name):
        """DOM id: stable at levels < 4, per-session random at level 4."""
        if self.level < 4:
            return name
        return name + "_" + hashlib.sha1(f"{self.sess.sid}|{name}".encode()).hexdigest()[:6]

    def tpl(self, s, **ids):
        """Substitute @@name@@ in a JS/HTML template with U(name)."""
        return re.sub(r"@@(\w+)@@", lambda m: self.U(m[1]), s)

    # ---- document helpers -------------------------------------------------
    def is_image(self, doc):
        return self.level >= 4 and H(self.seed, "img", doc["doc_id"]) % 100 < 15

    def is_noisy(self, doc):
        return self.level >= 4 and H(self.seed, "noise", doc["doc_id"]) % 100 < 35

    def doc_text(self, doc):
        t = doc["text"]
        if self.is_noisy(doc):
            t = add_noise(t, H(self.seed, "n2", doc["doc_id"]))
        return t.replace("\f", PAGE_BREAK) if "\f" in t else t

    def split_doc(self, doc):
        """-> ('img', token) | ('text', head, tail|None)."""
        if self.is_image(doc):
            return ("img", self.sess.mint("img", doc["doc_id"]))
        t = self.doc_text(doc)
        if self.level >= 2 and "\f" in doc["text"]:        # long-form letter: collapse everything after page 1
            return ("text", t[:t.find(PAGE_BREAK)], t[t.find(PAGE_BREAK):])
        if self.level >= 2 and len(t) > LONG:
            cut = t.rfind("\n", 0, 450)
            cut = cut if cut > 0 else 450
            return ("text", t[:cut], t[cut:])
        return ("text", t, None)


def add_noise(text, s):
    r = random.Random(s)
    out = []
    for line in text.split("\n"):
        parts = re.split(r"( +)", line)
        for i, p in enumerate(parts):
            if p and p[0] == " " and 0 < i < len(parts) - 1:
                x = r.random()
                if x < 0.12:
                    parts[i] = p + " " * r.randint(1, 3)
                elif x < 0.17 and len(p) == 1:
                    parts[i] = "\n"
        out.append("".join(parts))
    return "\n".join(out)


# ---- cursors (opaque, keyset based; no offsets anywhere) ------------------
def enc_cur(s):
    return base64.urlsafe_b64encode(s.encode()).decode().rstrip("=")


def dec_cur(c):
    if not c:
        return None
    try:
        return base64.urlsafe_b64decode(c + "=" * (-len(c) % 4)).decode()
    except Exception:
        return None


def default_range(ctx):
    return "3m" if ctx.level >= 2 else "all"


def parse_date(txt):
    """Free-text date (dd/mm/yyyy, d.m.yy, yyyy-mm-dd) -> ISO or None."""
    import datetime as dt
    t = txt.strip()
    for pat, order in ((r"^(\d{4})-(\d{1,2})-(\d{1,2})$", "ymd"), (r"^(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4})$", "dmy")):
        m = re.match(pat, t)
        if m:
            a, b, c = map(int, m.groups())
            y, mo, d = (a, b, c) if order == "ymd" else (c + 2000 if c < 100 else c, b, a)
            try:
                return dt.date(y, mo, d).isoformat()
            except ValueError:
                return None
    return None


def get_range(ctx):
    r = ctx.get("range")
    if ctx.get("from"):                                   # free-text "from date" filter (mess level 3)
        iso = parse_date(ctx.get("from"))
        if iso:
            return "from:" + iso
    if r.startswith("from:") and parse_date(r[5:]):
        return r
    return r if r in ("3m", "12m", "all") else default_range(ctx)


def cutoff(p, rng):
    import datetime as dt
    if rng.startswith("from:"):
        return rng[5:]
    days = {"3m": 92, "12m": 366}.get(rng)
    if not days:
        return ""
    return (dt.date.fromisoformat(p.anchor) - dt.timedelta(days=days)).isoformat()


def list_docs(ctx, p, section, rng, after):
    """Newest-first keyset pagination. Returns (items, next_cursor)."""
    types = SECTIONS[section][1]
    cut = cutoff(p, rng)
    items = [d for d in p.docs if d["doc_type"] in types and d["date"] >= cut]
    cur = dec_cur(after)
    if cur:
        items = [d for d in items if f"{d['date']}|{d['doc_id']}" < cur]
    if ctx.level < 2:
        return items, None
    page = items[:PAGE]
    nxt = enc_cur(f"{page[-1]['date']}|{page[-1]['doc_id']}") if len(items) > PAGE else None
    return page, nxt


def count_docs(p, section):
    return sum(1 for d in p.docs if d["doc_type"] in SECTIONS[section][1])


# ---- cumulative lab grid ---------------------------------------------------
def grid(ctx, p, rng, cc, rc, skin):
    """Cumulative lab grid: rows = (lab, name-as-written, unit), cols = dates.
    cc = column cursor (dates, newest first, 10/page at levels>=2 for skins A/B),
    rc = row cursor (rows lazily loaded at level>=3).
    Returns dict(cols, rows(list of (key,head,cells)), next_cc, next_rc)."""
    cut = cutoff(p, rng)
    labs = [l for l in p.labs if l["date"] >= cut]
    dates = sorted({l["date"] for l in labs}, reverse=True)
    cur = dec_cur(cc)
    if cur:
        dates = [d for d in dates if d < cur]
    next_cc = None
    if ctx.level >= 2 and skin in "AB" and len(dates) > PAGE:
        dates = dates[:PAGE]
        next_cc = enc_cur(dates[-1])
    dset = set(dates)
    cells = {}
    for l in labs:
        if l["date"] in dset:
            cells.setdefault((l["lab"], l["name"], l["unit"]), {})[l["date"]] = l
    keys = sorted(cells, key=lambda k: (k[0], k[1].lower(), k[2]))
    rcur = dec_cur(rc)
    if rcur:
        keys = [k for k in keys if "|".join(k) > rcur]
    next_rc = None
    if ctx.level >= 3 and len(keys) > 8:
        keys = keys[:8]
        next_rc = enc_cur("|".join(keys[-1]))
    rows = [(k, [cells[k].get(d) for d in dates]) for k in keys]
    return dict(cols=dates, rows=rows, next_cc=next_cc, next_rc=next_rc)


def cell_html(ctx, l, skin):
    """One grid cell. Some values live only in a title attribute."""
    if not l:
        return ""
    ref = f"{l['value']} {l['unit']} (טווח {l['ref']})" + (" " + l["flag"] if l["flag"] else "")
    pct = 25 if ctx.level >= 4 else (15 if skin == "C" else 0)
    if pct and H(ctx.seed, "tip", l["doc_id"], l["name"]) % 100 < pct:
        return f'<span title="{E(ref)}">●</span>'
    flag = f' <b class="fl">{l["flag"]}</b>' if l["flag"] else ""
    tip = f' title="טווח: {E(l["ref"])}"' if skin == "C" else ""
    if ctx.mess >= 2:
        import mess
        alt = mess.grid_cell(ctx, l, E(l["value"]), l["flag"])
        if alt:
            return f"<span{tip}>{alt}</span>"
    return f"<span{tip}>{E(l['value'])}{flag}</span>"


def p_key(*a):
    return "|".join(a)


def grid_rows_html(ctx, g, skin, ncols_extra=2, cur_params=""):
    out = []
    for (lab, name, unit), vals in g["rows"]:
        tds = "".join(f"<td>{cell_html(ctx, l, skin)}</td>" for l in vals)
        if ctx.mess >= 2:
            import mess
            head = mess.grid_head(ctx, (p_key(lab, name, unit),), name)
        else:
            head = f'<th dir="auto">{E(name)}</th>'
        out.append(f'<tr>{head}<td dir="ltr">{E(unit)}</td>'
                   f'<td class="src">{E(lab)}</td>{tds}</tr>')
    if g["next_rc"]:
        n = len(g["cols"]) + 3
        out.append(f'<tr data-next="{g["next_rc"]}" class="sentinel"><td colspan="{n}">טוען…</td></tr>')
    return "".join(out)


def grid_head_html(g):
    ths = "".join(f"<th>{fmt_date(d)}</th>" for d in g["cols"])
    return f"<tr><th>בדיקה</th><th>יחידות</th><th>מעבדה</th>{ths}</tr>"


def resp(body="", status=200, ctype="text/html; charset=utf-8", headers=None):
    return status, ctype, body if isinstance(body, bytes) else body.encode(), headers or {}


def type_he(d):
    return TYPE_HE.get(d["doc_type"], d["doc_type"])


def render_text_html(t, mode="pre"):
    if mode == "br":
        return "<br>".join(E(x) for x in t.split("\n"))
    return E(t)


def sim_js():
    return r"""
function sx(url, ok){var x=new XMLHttpRequest();x.open('GET',url);
 x.setRequestHeader('X-Requested-With','XMLHttpRequest');
 x.onload=function(){ if(x.status==401){location.href='/login?next='+encodeURIComponent(location.pathname+location.search);return;}
  ok(x.responseText,x.status);};
 x.onerror=function(){ok('<div class="err">שגיאת תקשורת</div>',0)};x.send();}
function lazyInit(box, base){
 function arm(){ var s=box.querySelector('[data-next]'); if(!s) return;
  var io=new IntersectionObserver(function(es){ if(!es[0].isIntersecting) return; io.disconnect();
   var nx=s.getAttribute('data-next');
   sx(base+(base.indexOf('?')<0?'?':'&')+'after='+encodeURIComponent(nx), function(h){
     s.remove(); box.insertAdjacentHTML('beforeend',h); arm(); }); }, {rootMargin:'60px'});
  io.observe(s);} arm();}
"""
