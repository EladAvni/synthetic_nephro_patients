"""Skin A: "circa 2005": frameset, tables, <font> tags, query-string URLs, popups."""
from urllib.parse import quote

import mess
from common import (E, RANGES, SECTIONS, H, Ctx, count_docs, get_range, grid, grid_head_html,
                    grid_rows_html, list_docs, resp, type_he)
from data import SECTION_ORDER, fmt_date

FONT = '<font face="Arial, Helvetica" size="2">'
BODY = '<body bgcolor="#d6dde6" text="#000000" link="#000099" vlink="#551a8b" leftmargin="6" topmargin="6">'
TH = 'bgcolor="#8aa0b8"'
NAVNAMES = [("summary", "סיכום"), ("visits", "ביקורים"), ("labs", "דוחות מעבדה"), ("labgrid", "מעבדה מצטברת"),
            ("imaging", "הדמיה"), ("letters", "מכתבי שחרור"), ("meds", "תרופות"), ("dx", "אבחנות")]


def page(ctx, title, body, js="", head=""):
    return resp(f"""<!DOCTYPE html>
<html dir="rtl" lang="he"><head><meta charset="utf-8"><title>{E(title)}</title>{head}
<script src="/static/sim.js"></script></head>{BODY}{FONT}{mess.banner(ctx)}{body}{mess.decor(ctx, ctx.path)}</font>
<script>{js}</script></body></html>""")


def get_patient(ctx):
    pid = ctx.get("pid")
    p = ctx.cfg.patients.get(pid)
    if p:
        ctx.pid = pid
    return p


def banner_html(p):
    i = p.info
    sex = "נקבה" if i["sex"] == "F" else "זכר"
    return (f'<table width="100%" border="1" cellpadding="3" cellspacing="0" bgcolor="#ffffcc"><tr>'
            f'<td><font face="Arial" size="3"><b>{E(p.full_name)}</b></font></td>'
            f'<td>ת.ז.: {E(i["fake_id"])}</td><td>מין: {sex}</td><td>ת. לידה: {fmt_date(i["birth_date"])}</td>'
            f'<td>גיל: {p.age}</td></tr></table>')


def dx_html(p, ctx=None):
    if ctx is not None and ctx.mess >= 2:
        return f"<b>אבחנות</b><br>{mess.dx_block(ctx, p)}"
    rows = "".join(f'<tr><td>{E(d["code"])}</td><td dir="ltr">{E(d["name"])}</td></tr>' for d in p.dx)
    return (f'<b>אבחנות</b><table border="1" cellpadding="3" cellspacing="0" bgcolor="#ffffff">'
            f'<tr {TH}><td>קוד</td><td>אבחנה</td></tr>{rows}</table>')


def meds_html(p, ctx=None):
    if ctx is not None and ctx.mess >= 2:
        asof = fmt_date(p.meds_doc["date"]) if p.meds_doc else ""
        return f"<b>תרופות קבועות (נכון ל-{asof})</b><br>{mess.meds_block(ctx, p)}"
    rows = "".join(f'<tr><td dir="ltr">{E(m["name"])}</td><td dir="ltr">{E(m["dose"])}</td><td>{E(m["freq"])}</td></tr>'
                   for m in p.meds)
    asof = fmt_date(p.meds_doc["date"]) if p.meds_doc else ""
    return (f'<b>תרופות קבועות (נכון ל-{asof})</b><table border="1" cellpadding="3" cellspacing="0" bgcolor="#ffffff">'
            f'<tr {TH}><td>תרופה</td><td>מינון</td><td>תדירות</td></tr>{rows}</table>')


def summary_html(p, ctx=None):
    cnt = "".join(f"<li>{SECTIONS[s][0]}: {count_docs(p, s)}</li>" for s in SECTION_ORDER)
    return f"<b>סיכום תיק</b><ul>{cnt}</ul>{dx_html(p, ctx)}<br>{meds_html(p, ctx)}"


# ---------------------------------------------------------------- documents
def doc_body(ctx, p, d):
    s = ctx.split_doc(d)
    if s[0] == "img":
        return f'<img src="/img/{s[1]}.png" border="1" alt="">'
    mid = ctx.U("more")
    out = f'<pre dir="auto">{E(s[1])}'
    if s[2] is None:
        return out + "</pre>"
    if ctx.level >= 3:
        return (out + f'<span id="{mid}"></span></pre><a href="javascript:void(0)" id="{mid}_l" onclick="'
                f"sx('/a/x/tail?pid={p.pid}&doc={d['doc_id']}',function(h){{document.getElementById('{mid}').textContent=h;"
                f"document.getElementById('{mid}_l').style.display='none';}})\">הצג עוד</a>")
    return (out + f'<span id="{mid}" style="display:none">{E(s[2])}</span></pre><a href="javascript:void(0)" '
            f"onclick=\"document.getElementById('{mid}').style.display='inline';this.style.display='none'\">הצג עוד</a>")


def doc_head(d):
    return (f'<table border="0" cellpadding="2"><tr><td><b>{type_he(d)}</b></td><td>{fmt_date(d["date"])}</td>'
            f'<td>{E(d["department"])}</td><td>{E(d["author"] or "")}</td></tr></table>')


def doc_page(ctx, p, d, popup=False):
    back = "" if popup else '<a href="javascript:history.back()">« חזרה</a><br>'
    return page(ctx, "מסמך", back + doc_head(d) + doc_body(ctx, p, d) + mess.doc_notes(ctx, (p.pid, d["doc_id"])))


# ---------------------------------------------------------------- lists
def link_for(ctx, p, d):
    url = f"/a/main?pid={p.pid}&doc={d['doc_id']}"
    if ctx.level >= 3 and H(ctx.seed, "popup", d["doc_id"]) % 2 == 0:
        return (f'<a href="javascript:void(0)" onclick="window.open(\'/a/popup?pid={p.pid}&doc={d["doc_id"]}\','
                f"'d{H(d['doc_id']) % 9999}','width=720,height=600,scrollbars=1,resizable=1');return false\">")
    return f'<a href="{url}">'


def list_rows(ctx, p, items):
    if ctx.mess >= 1:
        out = ""
        for d in items:
            ao = link_for(ctx, p, d)
            ao, ac = mess.link(ctx, (d["doc_id"],), ao)
            if ctx.mess >= 2:
                inner = mess.row_inner(ctx, (d["doc_id"],), ao, ac, fmt_date(d["date"]), d["department"], type_he(d), d["author"])
                out += f'<tr bgcolor="#ffffff"><td colspan="4">{mess.stray(ctx, (d["doc_id"],))}{inner}</td></tr>'
            else:
                out += (f'<tr bgcolor="#ffffff"><td>{ao}{fmt_date(d["date"])}{ac}</td><td>{E(d["department"])}</td>'
                        f'<td>{type_he(d)}</td><td>{E(d["author"] or "")}</td></tr>')
            out += mess.comment_after(ctx, (p.pid, d["doc_id"]), lambda c: f'<tr><td colspan="4">{c}</td></tr>')
        return out
    return "".join(f'<tr bgcolor="#ffffff"><td>{link_for(ctx, p, d)}{fmt_date(d["date"])}</a></td><td>{E(d["department"])}</td>'
                   f'<td>{type_he(d)}</td><td>{E(d["author"] or "")}</td></tr>' for d in items)


def filter_form(ctx, p, sec, rng):
    if ctx.mess >= 3:
        w = mess.range_widget(ctx, "A", f"/a/main?pid={p.pid}&sec={sec}", rng, {"pid": p.pid, "sec": sec})
        if w:
            return w
    opts = "".join(f'<option value="{k}"{" selected" if k == rng else ""}>{E(t)}</option>' for k, t, _ in RANGES)
    return (f'<form method="get" action="/a/main"><input type="hidden" name="pid" value="{p.pid}">'
            f'<input type="hidden" name="sec" value="{sec}">תקופה: <select name="range">{opts}</select> '
            f'<input type="submit" value="סנן"></form>')


def list_page(ctx, p, sec):
    rng, after = get_range(ctx), ctx.get("after")
    items, nxt = list_docs(ctx, p, sec, rng, after)
    rows = list_rows(ctx, p, items)
    base = f"/a/main?pid={p.pid}&sec={sec}&range={rng}"
    if ctx.get("more"):
        sent = f'<tr data-next="{nxt}"><td colspan="4">טוען…</td></tr>' if nxt else ""
        return resp(rows + sent)
    lazy = ctx.level >= 3
    head = f"<b>{SECTIONS[sec][0]}</b><br>"
    if ctx.level >= 2:
        head += filter_form(ctx, p, sec, rng)
    attr = f' id="{ctx.U("lst")}"'
    sent = f'<tr data-next="{nxt}"><td colspan="4">טוען…</td></tr>' if (lazy and nxt) else ""
    tbl = (f'<table width="100%" border="1" cellpadding="3" cellspacing="0"><tr {TH}><td>תאריך</td><td>מחלקה</td><td>סוג</td>'
           f'<td>רופא</td></tr><tbody{attr}>{rows or "<tr><td colspan=4>אין מסמכים בתקופה זו</td></tr>"}{sent}</tbody></table>')
    pg = ""
    if ctx.level >= 2 and not lazy:
        if after:
            pg += f'<a href="{base}">« לתחילה</a> '
        if nxt:
            pg += f'<a href="{base}&after={nxt}">הבא »</a>'
    js = f"lazyInit(document.getElementById('{ctx.U('lst')}'),'{base}&more=1');" if lazy else ""
    return page(ctx, SECTIONS[sec][0], head + tbl + pg, js)


def labgrid_page(ctx, p, inner):
    sec = "labgrid_in" if inner else "labgrid"
    rng, cc, rc = get_range(ctx), ctx.get("cc"), ctx.get("after")
    if ctx.level >= 3 and not inner:                      # the grid lives in an iframe at level 3+
        return page(ctx, "מעבדה", f'<b>תוצאות מעבדה מצטברות</b><br><iframe src="/a/main?pid={p.pid}&sec=labgrid_in&range={rng}" '
                                  f'width="100%" height="560" frameborder="1"></iframe>')
    g = grid(ctx, p, rng, cc, rc, "A")
    base = f"/a/main?pid={p.pid}&sec=labgrid_in&range={rng}" + (f"&cc={cc}" if cc else "")
    if ctx.get("more"):
        return resp(grid_rows_html(ctx, g, "A"))
    head = "<b>תוצאות מעבדה מצטברות</b><br>"
    if ctx.level >= 2:
        head += filter_form(ctx, p, sec, rng)
    tid = ctx.U("lg")
    tbl = (f'<table border="1" cellpadding="2" cellspacing="0" bgcolor="#ffffff"><font size="1"><thead>{grid_head_html(g)}</thead>'
           f'<tbody id="{tid}">{grid_rows_html(ctx, g, "A")}</tbody></font></table>')
    pg = ""
    if g["next_cc"]:
        pg += f'<br><a href="/a/main?pid={p.pid}&sec={sec}&range={rng}&cc={g["next_cc"]}">תאריכים ישנים יותר »</a>'
    if cc:
        pg += f'<br><a href="/a/main?pid={p.pid}&sec={sec}&range={rng}">« תאריכים חדשים</a>'
    js = f"lazyInit(document.getElementById('{tid}'),'{base}&more=1');" if ctx.level >= 3 else ""
    return page(ctx, "מעבדה", head + tbl + pg, js)


def main_page(ctx, p):
    if ctx.get("doc"):
        d = p.by_id.get(ctx.get("doc"))
        return doc_page(ctx, p, d) if d else None
    sec = ctx.get("sec", "summary")
    if sec in SECTIONS:
        return list_page(ctx, p, sec)
    if sec in ("labgrid", "labgrid_in"):
        return labgrid_page(ctx, p, sec == "labgrid_in")
    if sec == "meds":
        return page(ctx, "תרופות", meds_html(p, ctx))
    if sec == "dx":
        return page(ctx, "אבחנות", dx_html(p, ctx))
    return page(ctx, "סיכום", summary_html(p, ctx))


# ---------------------------------------------------------------- shell
def full_page(ctx, p):
    parts = [banner_html(p), "<hr>", summary_html(p, ctx), "<hr>"]
    g = grid(ctx, p, "all", "", "", "A")
    parts.append(f'<b>תוצאות מעבדה מצטברות</b><table border="1" cellpadding="2" cellspacing="0" bgcolor="#ffffff">'
                 f'<thead>{grid_head_html(g)}</thead><tbody>{grid_rows_html(ctx, g, "A")}</tbody></table><hr>')
    for sec in SECTION_ORDER:
        parts.append(f"<h3>{SECTIONS[sec][0]}</h3>")
        for d in [d for d in p.docs if d["doc_type"] in SECTIONS[sec][1]]:
            parts.append(doc_head(d) + doc_body(ctx, p, d) + "<hr>")
    return page(ctx, p.full_name, "".join(parts))


def frameset(ctx, p):
    pid = p.pid
    return resp(f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{E(p.full_name)}</title></head>
<frameset rows="62,*" frameborder="1" border="2"><frame name="banner" src="/a/banner?pid={pid}" scrolling="no">
<frameset cols="*,170"><frame name="main" src="/a/main?pid={pid}&sec=summary"><frame name="nav" src="/a/nav?pid={pid}"></frameset>
<noframes><body>נדרש דפדפן התומך ב-frames</body></noframes></frameset></html>""")


def nav_page(ctx, p):
    links = "".join(f'<tr><td><a href="/a/main?pid={p.pid}&sec={k}" target="main">{n}</a></td></tr>' for k, n in NAVNAMES)
    return page(ctx, "ניווט", f'<table cellpadding="4">{links}<tr><td><hr><a href="/a/" target="_top">חיפוש מטופל</a></td></tr></table>')


def search_page(ctx):
    q = ctx.get("q").strip()
    res = [p for p in ctx.cfg.patients.values() if not q or q in p.full_name or q in p.info["fake_id"]]
    rows = "".join(f'<tr bgcolor="#ffffff"><td><a href="/a/pt?pid={p.pid}">{E(p.full_name)}</a></td><td>{E(p.info["fake_id"])}</td>'
                   f'<td>{"נקבה" if p.info["sex"] == "F" else "זכר"}</td><td>{fmt_date(p.info["birth_date"])}</td></tr>' for p in res)
    return page(ctx, "חיפוש מטופל", f'<center><font size="4"><b>מערכת תיק רפואי – חיפוש מטופל</b></font>'
                f'<form method="get" action="/a/"><input name="q" id="{ctx.U("q")}" value="{E(q)}"> <input type="submit" value="חפש"></form>'
                f'<table border="1" cellpadding="3" cellspacing="0"><tr {TH}><td>שם</td><td>ת.ז.</td><td>מין</td><td>תאריך לידה</td></tr>{rows}</table></center>')


def handle(ctx: Ctx):
    name = ctx.path.strip("/").split("/", 1)[1] if "/" in ctx.path.strip("/") else ""
    if name == "":
        return search_page(ctx)
    if name == "x/tail":
        p = get_patient(ctx)
        d = p.by_id.get(ctx.get("doc")) if p else None
        return resp(ctx.split_doc(d)[2] or "", ctype="text/plain; charset=utf-8") if d else None
    p = get_patient(ctx)
    if not p:
        return None
    if name == "pt":
        return full_page(ctx, p) if ctx.level == 0 else frameset(ctx, p)
    if name == "banner":
        return page(ctx, "banner", banner_html(p))
    if name == "nav":
        return nav_page(ctx, p)
    if name == "main":
        return main_page(ctx, p)
    if name == "popup":
        d = p.by_id.get(ctx.get("doc"))
        return doc_page(ctx, p, d, popup=True) if d else None
    return None
