"""The "mess" layer (--mess 0..3): the UI must not be trusted for anything.

1  free text:     system banners, sidebar/footer decor, nurse/admin/patient comments interleaved with lists and
                  under documents (text from simemr/corpus/*.json, written offline by gen_corpus.py)
2  messy markup:  per-record markup variants for meds, diagnoses, lab rows/cells and list rows (nested layout tables,
                  unclosed tags, &nbsp; padding, text split over spans, <br>-separated runs)
3  hostile UI:    odd filter widgets (links / custom dropdown / free-text date box instead of <select>),
                  clickables that are <span>s with no href, stray unclosed tags
Everything is deterministic per seed. Corpus text is filler: it never states labs, drugs or diagnoses.
"""
import json
import re
from pathlib import Path

from common import E, H

CORPUS_DIR = Path(__file__).parent / "corpus"
_C = {}
ALLOWED_TAGS = {"table", "tr", "td", "th", "div", "span", "font", "b", "i", "u", "br", "p", "ul", "li", "center",
                "small", "tbody", "thead"}
ALLOWED_ATTRS = {"style", "color", "border", "cellpadding", "cellspacing", "colspan", "rowspan", "bgcolor", "width",
                 "size", "face", "align", "class"}
TAG = re.compile(r"<(/?)([a-zA-Z][a-zA-Z0-9]*)([^<>]*)>")
ATTR = re.compile(r"([a-zA-Z-]+)\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)")
COMMENT = re.compile(r"<!--.*?-->", re.S)


def corpus(cat):
    if cat not in _C:
        f = CORPUS_DIR / f"{cat}.json"
        _C[cat] = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    return _C[cat]


def pick(ctx, cat, *key):
    items = corpus(cat)
    return items[H(ctx.seed, cat, *key) % len(items)] if items else ""


def sanitize(html):
    """Allowlist tags/attributes; drops scripts, handlers, links, images and url()/expression() styles."""
    html = COMMENT.sub("", html)

    def fix(m):
        close, tag, attrs = m[1], m[2].lower(), m[3]
        if tag not in ALLOWED_TAGS:
            return ""
        if close:
            return f"</{tag}>"
        keep = []
        for a in ATTR.finditer(attrs):
            n, v = a[1].lower(), a[2]
            if n in ALLOWED_ATTRS and not re.search(r"url\(|expression|javascript|@import", v, re.I):
                keep.append(f"{n}={v}")
        return f"<{tag}{' ' + ' '.join(keep) if keep else ''}>"
    return TAG.sub(fix, html)


# ------------------------------------------------------------------ level 1: free text
def banner(ctx):
    if ctx.mess < 1:
        return ""
    t = pick(ctx, "system_banner", "banner", ctx.path)
    if not t:
        return ""
    v = H(ctx.seed, "bv", ctx.path) % 3
    if v == 0:
        return f'<div style="background:#ffffe0;border:1px solid #cc9;padding:3px;font-size:12px">⚠ {E(t)}</div>'
    if v == 1:
        return f'<table width="100%" bgcolor="#eeeeee"><tr><td><font size="1" color="#990000"><b>{E(t)}</b></font></td></tr></table>'
    return f'<p style="margin:2px;color:#666;font-size:11px"><i>{E(t)}</i>'


def decor(ctx, key):
    if ctx.mess < 1:
        return ""
    t = pick(ctx, "decor_html", "decor", key)
    return f'<div style="overflow:hidden;max-height:110px;margin-top:10px">{sanitize(t)}</div>' if t else ""


def _note_text(ctx, key):
    cat = ("nurse_note", "admin_note", "patient_said")[H(ctx.seed, "nc", *key) % 3]
    return cat, pick(ctx, cat, *key)


LABEL = {"nurse_note": "הערת אחות", "admin_note": "מזכירות", "patient_said": "מפי המטופל"}


def comment_html(ctx, key):
    cat, t = _note_text(ctx, key)
    if not t:
        return ""
    lab = LABEL[cat] if H(ctx.seed, "lab", *key) % 2 else ""      # half of the notes have no label
    v = H(ctx.seed, "cv", *key) % 4
    body = E(t).replace("\n", "<br>")
    if v == 0:
        return f'<div style="margin:3px 10px;color:#555;font-size:12px">{"<b>" + lab + ":</b> " if lab else ""}{body}</div>'
    if v == 1:
        return f'<font color="#666666" size="1">{"[" + lab + "] " if lab else ""}<i>{body}</i></font><br>'
    if v == 2:
        return f'<table><tr><td width="12"></td><td style="font-size:11px;color:#777">{lab}</td><td>{body}</td></tr></table>'
    return f'<p style="font-size:12px;color:#444">{body}'


def comment_after(ctx, key, wrap):
    """~25% of list rows are followed by a free-text comment. wrap(html) adapts it to the container."""
    if ctx.mess < 1 or H(ctx.seed, "cmt", *key) % 100 >= 25:
        return ""
    c = comment_html(ctx, key)
    return wrap(c) if c else ""


def doc_notes(ctx, key):
    """Free text under (outside of) a document body."""
    if ctx.mess < 1 or H(ctx.seed, "dn", *key) % 100 >= 40:
        return ""
    return "".join(comment_html(ctx, key + (i,)) for i in range(1 + H(ctx.seed, "dn2", *key) % 2))


# ------------------------------------------------------------------ level 2: messy markup
def _split(s):
    i = s.find(" ", max(1, len(s) // 3))
    return (s[:i], s[i:]) if i > 0 else (s, "")


def med_line(ctx, key, m):
    n, d, f = E(m["name"]), E(m["dose"]), E(m["freq"])
    v = H(ctx.seed, "med", *key) % 6
    a, b = _split(n)
    return [
        f"<div><b>{n}</b> &nbsp; {d} &nbsp; {f}</div>",
        f'<table><tr><td>{n}</td><td>&nbsp;{d}</td><td>&nbsp;{f}</td></tr></table>',
        f'<p><font size="2">{n}&nbsp;&nbsp;&nbsp;{d}<br>{f}',
        f"<span>{n}</span> - <span>{d}</span> <span>{f}</span><br>",
        f"<div><span>{a}</span><span>{b}</span><br><font color=\"#555\">{d} / {f}</font></div>",
        f"<div>{n}<br>&nbsp;&nbsp;{d}&nbsp;&nbsp;{f}</div>",
    ][v] if ctx.mess >= 2 else ""


def dx_line(ctx, key, d):
    c, n = E(d["code"]), E(d["name"])
    v = H(ctx.seed, "dx", *key) % 5
    return [
        f"<div>{c} &nbsp;|&nbsp; {n}</div>",
        f"<table><tr><td>{c}</td><td>{n}</td></tr></table>",
        f"<p><b>{c}</b> <font size=\"2\">{n}",
        f"<span>{c}</span><span> - </span><span>{n}</span><br>",
        f"<div><font color=\"#555\">({c})</font> {n}</div>",
    ][v]


def meds_block(ctx, p):
    return "".join(med_line(ctx, (p.pid, i), m) for i, m in enumerate(p.meds))


def dx_block(ctx, p):
    return "".join(dx_line(ctx, (p.pid, i), d) for i, d in enumerate(p.dx))


def row_inner(ctx, key, a_open, a_close, date, dept, typ, author):
    """Inner markup of a document list entry (the skin supplies the container and the link tags)."""
    date, dept, typ, author = E(date), E(dept), E(typ), E(author or "")
    v = H(ctx.seed, "row", *key) % 5
    return [
        f"{a_open}<b>{date}</b>{a_close} – {dept} – {typ}<br><small>{author}</small>",
        f'<table width="100%"><tr><td width="90">{a_open}{date}{a_close}</td><td>{dept}</td><td>{typ}</td><td>{author}</td></tr></table>',
        f'<font size="2">{a_open}<u>{date}</u>{a_close}&nbsp;&nbsp;<span>{dept}</span> | {typ} <i>{author}',
        f"<div>{typ} {a_open}({date}){a_close}</div><div style=\"font-size:11px\">{dept}&nbsp;{author}</div>",
        f"{a_open}{date} &nbsp; {typ}{a_close}<br>{dept}<span style=\"color:#888\"> / {author}</span>",
    ][v]


def link(ctx, key, a_open):
    """Level 3: ~1/3 of links become spans with an onclick / data-x handler and no href."""
    close = "</a>"
    if ctx.mess < 3 or H(ctx.seed, "lk", *key) % 3:
        return a_open, close
    style = 'style="cursor:pointer;color:#06c;text-decoration:underline"'
    dx = re.search(r'data-x="([^"]*)"', a_open)
    if dx:
        return f'<span data-x="{dx[1]}" {style}>', "</span>"
    hr = re.search(r'href="(/[^"]*)"', a_open)
    if hr:
        return f'<span onclick="location.href=\'{hr[1]}\'" {style}>', "</span>"
    return a_open, close


def grid_cell(ctx, l, text, flag):
    """Variants of a numeric lab cell content (value + optional flag)."""
    v = H(ctx.seed, "gc", l["doc_id"], l["name"]) % 6
    fl = f'<b class="fl">{flag}</b>' if flag else ""
    return [
        None,
        f'<font size="1">{text}&nbsp;{fl}</font>',
        f"<div>{text}</div><div>{fl}</div>",
        f"&nbsp;{text}&nbsp;&nbsp;{fl}",
        f"<span>{text}</span><span> {fl}</span>",
        None,
    ][v]


def grid_head(ctx, key, name):
    v = H(ctx.seed, "gh", *key) % 4
    a, b = _split(name)
    if v == 0:
        return f'<th dir="auto">{E(name)}</th>'
    if v == 1:
        return f'<td dir="auto"><b>{E(name)}</b></td>'
    if v == 2:
        return f'<th dir="auto"><font size="1"><span>{E(a)}</span><span>{E(b)}</span></font></th>'
    return f'<td dir="auto"><div style="font-weight:bold">{E(name)}&nbsp;</div></td>'


# ------------------------------------------------------------------ level 3: hostile filter widgets
RANGE_LABELS = [("3m", "3 חודשים"), ("12m", "שנה"), ("all", "הכל")]


def range_widget(ctx, skin, base, rng, aform=None):
    """Returns HTML, or None to use the skin's default <select>. base = URL without range, may contain '?'."""
    v = H(ctx.seed, "filter", skin) % 4
    if v == 0:
        return None
    sep = "&" if "?" in base else "?"

    def attrs(k):
        u = f"{base}{sep}range={k}"
        return f'href="{u}"' if skin == "A" else f'href="#" data-x="{u}"'
    cur = rng if rng in ("3m", "12m", "all") else ""
    if v == 1:
        links = " | ".join(f'<a {attrs(k)}>{"<b>" + t + "</b>" if k == cur else t}</a>' for k, t in RANGE_LABELS)
        return f'<div class="flt">הצג: {links}</div>'
    if v == 2:
        items = "".join(f'<li><a {attrs(k)}>{t}</a></li>' for k, t in RANGE_LABELS)
        cur_t = dict(RANGE_LABELS).get(cur, "מותאם")
        return (f'<div class="flt"><div onclick="this.querySelector(\'ul\').style.display='
                f'(this.querySelector(\'ul\').style.display===\'block\'?\'none\':\'block\')" '
                f'style="display:inline-block;border:1px solid #888;padding:2px 8px;cursor:pointer;background:#fff">'
                f'סינון: {cur_t} ▾<ul style="display:none;position:absolute;z-index:50;background:#fff;border:1px solid #888;'
                f'list-style:none;margin:2px 0 0;padding:4px">{items}</ul></div></div>')
    # v == 3: free-text date box ("from date"), no preset choices
    if skin == "A":
        hid = "".join(f'<input type="hidden" name="{k}" value="{E(val)}">' for k, val in (aform or {}).items())
        return (f'<form method="get" action="/a/main" class="flt">{hid}מתאריך (dd/mm/yyyy): '
                f'<input name="from" size="10"> <input type="submit" value="הצג"> '
                f'<a href="{base}{sep}range=all">כל התקופה</a></form>')
    return (f'<div class="flt">מתאריך: <input size="10" placeholder="dd/mm/yyyy"><button type="button" '
            f'onclick="fromGo(this,\'{base}\')">הצג</button> <a {attrs("all")}>כל התקופה</a></div>')


def stray(ctx, key):
    """Level 3: occasionally leave unclosed tags behind (browsers auto-close them at the container end)."""
    if ctx.mess < 3 or H(ctx.seed, "st", *key) % 7:
        return ""
    return ("<font color=\"#336\">", "<b>", "<center>", "<span style=\"font-size:11px\">")[H(ctx.seed, "st2", *key) % 4]
