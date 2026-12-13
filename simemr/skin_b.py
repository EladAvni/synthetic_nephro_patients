"""Skin B: "circa 2012 portal": tabs, XHR content, paginated lists, collapsed letters."""
from urllib.parse import quote

import mess
from common import (E, RANGES, SECTIONS, Ctx, count_docs, enc_cur, get_range, grid, grid_head_html,
                    grid_rows_html, list_docs, resp, type_he)
from data import SECTION_ORDER, fmt_date

CSS = """
body{font-family:'Segoe UI',Arial,sans-serif;margin:0;background:#eef1f5;color:#222;font-size:14px}
#top{background:#2c4f7c;color:#fff;padding:8px 18px;font-size:16px}#top a{color:#cfe0f5;margin-right:18px}
.banner{background:#fff;border-bottom:3px solid #2c4f7c;padding:10px 18px}.banner b{font-size:18px}
.banner span{margin-left:18px;color:#444}
.tabs{background:#dfe6ef;padding:0 12px}.tabs a.tab{display:inline-block;padding:9px 16px;color:#234;text-decoration:none}
.tabs a.on{background:#fff;font-weight:bold;border-top:2px solid #2c4f7c}
.content{background:#fff;margin:0 12px;padding:14px;min-height:300px}
.r{padding:7px 4px;border-bottom:1px solid #e3e7ec}.r a{color:#17407a;text-decoration:none}.r small{color:#777}
.doc{white-space:pre-wrap;font-family:Consolas,'Courier New',monospace;background:#fafbfc;border:1px solid #dde;padding:10px;line-height:1.5}
.more{display:inline-block;margin-top:6px}.flt{margin:6px 0 10px}.pager a{margin-left:12px}
table.g{border-collapse:collapse;font-size:12px}table.g th,table.g td{border:1px solid #cdd;padding:3px 6px;white-space:nowrap}
.gridwrap{overflow-x:auto;max-width:100%}.fl{color:#b00}.sentinel td,.sentinel{color:#888;text-align:center;height:24px}
.scan img{max-width:100%;border:1px solid #bbb}h2{font-size:16px;margin:14px 0 6px}.err{color:#a00}
"""

JS = r"""
function fromGo(b,base){var v=b.previousElementSibling.value;sx(base+(base.indexOf('?')<0?'?':'&')+'from='+encodeURIComponent(v),show);}
document.addEventListener('click',function(e){var a=e.target.closest('[data-x]'); if(!a)return; e.preventDefault();
 var t=a.getAttribute('data-t');
 if(a.classList.contains('tab')){document.querySelectorAll('a.tab').forEach(function(x){x.classList.remove('on')});a.classList.add('on');}
 sx(a.getAttribute('data-x'),function(h){
   if(t==='self'){a.previousElementSibling.append(h);a.remove();return;}
   show(h);});});
document.addEventListener('change',function(e){var s=e.target;
 if(s.matches&&s.matches('select[data-xs]')){sx(s.getAttribute('data-xs')+s.value,show);}});
function show(h){var box=document.getElementById('@@content@@'); box.innerHTML=h;
 box.querySelectorAll('[data-lazy]').forEach(function(l){lazyInit(l,l.getAttribute('data-lazy'));});}
"""


def page(ctx, title, body, extra_js=""):
    js = ctx.tpl(JS)
    return resp(f"""<!DOCTYPE html><html dir="rtl" lang="he"><head><meta charset="utf-8"><title>{E(title)}</title>
<style>{CSS}</style></head><body><div id="top"><b>פורטל מטופלים</b> <a href="/b/">חיפוש מטופל</a></div>
{mess.banner(ctx)}{body}{mess.decor(ctx, ctx.path)}<script src="/static/sim.js"></script><script>{js}{extra_js}</script></body></html>""")


def banner(p):
    i = p.info
    sex = "נקבה" if i["sex"] == "F" else "זכר"
    return (f'<div class="banner"><b>{E(p.full_name)}</b> <span>ת.ז. {E(i["fake_id"])}</span>'
            f'<span>מין: {sex}</span><span>תאריך לידה: {fmt_date(i["birth_date"])}</span>'
            f'<span>גיל: {p.age}</span></div>')


def get_patient(ctx, pid):
    p = ctx.cfg.patients.get(pid)
    if p:
        ctx.pid = pid
    return p


# ---------------------------------------------------------------- fragments
def dx_meds_html(p, ctx=None):
    if ctx is not None and ctx.mess >= 2:
        asof = fmt_date(p.meds_doc["date"]) if p.meds_doc else ""
        return (f"<h2>אבחנות</h2>{mess.dx_block(ctx, p)}<h2>תרופות קבועות (נכון ל-{asof})</h2>{mess.meds_block(ctx, p)}")
    dx = "".join(f"<tr><td>{E(d['code'])}</td><td dir='ltr'>{E(d['name'])}</td></tr>" for d in p.dx)
    meds = "".join(f"<tr><td dir='ltr'>{E(m['name'])}</td><td dir='ltr'>{E(m['dose'])}</td><td>{E(m['freq'])}</td></tr>"
                   for m in p.meds)
    asof = fmt_date(p.meds_doc["date"]) if p.meds_doc else ""
    return (f"<h2>אבחנות</h2><table class='g'><tr><th>קוד</th><th>אבחנה</th></tr>{dx}</table>"
            f"<h2>תרופות קבועות (נכון ל-{asof})</h2><table class='g'><tr><th>תרופה</th><th>מינון</th><th>תדירות</th></tr>{meds}</table>")


def summary_html(ctx, p):
    cnt = "".join(f"<li>{SECTIONS[s][0]}: {count_docs(p, s)}</li>" for s in SECTION_ORDER)
    return f"<h2>סיכום</h2><ul>{cnt}</ul>{dx_meds_html(p, ctx)}"


def row_html(ctx, p, d, back):
    url = f"/b/x/{p.pid}/doc/{d['doc_id']}?back={quote(back, safe='')}"
    if ctx.mess >= 1:
        ao, ac = mess.link(ctx, (d["doc_id"],), f'<a href="#" data-x="{url}">')
        inner = (mess.row_inner(ctx, (d["doc_id"],), ao, ac, fmt_date(d["date"]), d["department"], type_he(d), d["author"])
                 if ctx.mess >= 2 else
                 f'{ao}{fmt_date(d["date"])} · {E(d["department"])} · {type_he(d)}{ac} <small>{E(d["author"] or "")}</small>')
        cm = mess.comment_after(ctx, (p.pid, d["doc_id"]), lambda c: c)
        return f'<div class="r">{mess.stray(ctx, (d["doc_id"],))}{inner}</div>{cm}'
    return (f'<div class="r"><a href="#" data-x="{url}">{fmt_date(d["date"])} · {E(d["department"])} · {type_he(d)}</a>'
            f' <small>{E(d["author"] or "")}</small></div>')


def range_select(base, rng, ctx=None):
    if ctx is not None and ctx.mess >= 3:
        w = mess.range_widget(ctx, "B", base, rng)
        if w:
            return w
    sep = "&" if "?" in base else "?"
    opts = "".join(f'<option value="{k}"{" selected" if k == rng else ""}>{E(t)}</option>' for k, t, _ in RANGES)
    return f'<div class="flt">תקופה: <select data-xs="{base}{sep}range=">{opts}</select></div>'


def list_tab(ctx, p, sec):
    rng, after = get_range(ctx), ctx.get("after")
    base = f"/b/x/{p.pid}/tab/{sec}"
    items, nxt = list_docs(ctx, p, sec, rng, after)
    back = f"{base}?range={rng}" + (f"&after={after}" if after else "")
    rows = "".join(row_html(ctx, p, d, back) for d in items)
    if ctx.get("more"):                                   # lazy continuation: rows + next sentinel only
        return rows + (f'<div class="sentinel" data-next="{nxt}">טוען…</div>' if nxt else "")
    out = f"<h2>{SECTIONS[sec][0]}</h2>"
    if ctx.level >= 2:
        out += range_select(base, rng, ctx)
    lazy = ctx.level >= 3
    attr = f' data-lazy="{base}?range={rng}&more=1"' if lazy else ""
    sent = f'<div class="sentinel" data-next="{nxt}">טוען…</div>' if (lazy and nxt) else ""
    out += f'<div{attr}>{rows or "<i>אין מסמכים בתקופה זו</i>"}{sent}</div>'
    if ctx.level >= 2 and not lazy:
        pg = ""
        if after:
            pg += f'<a href="#" data-x="{base}?range={rng}">« לראשונה</a>'
        if nxt:
            pg += f'<a href="#" data-x="{base}?range={rng}&after={nxt}">הבא ›</a>'
        out += f'<div class="pager">{pg}</div>'
    return out


def grid_tab(ctx, p):
    rng, cc, rc = get_range(ctx), ctx.get("cc"), ctx.get("after")
    base = f"/b/x/{p.pid}/tab/labs"
    g = grid(ctx, p, rng, cc, rc, "B")
    rows = grid_rows_html(ctx, g, "B")
    if ctx.get("more"):
        return rows
    lazy = ctx.level >= 3
    q = f"range={rng}" + (f"&cc={cc}" if cc else "")
    attr = f' data-lazy="{base}?{q}&more=1"' if lazy else ""
    out = f"<h2>תוצאות מעבדה מצטברות</h2>"
    if ctx.level >= 2:
        out += range_select(base, rng, ctx)
    out += (f'<div class="pager"><a href="#" data-x="{base}?range={rng}&view=reports">דוחות בודדים</a></div>'
            f'<div class="gridwrap"><table class="g"><thead>{grid_head_html(g)}</thead>'
            f'<tbody{attr}>{rows}</tbody></table></div>')
    if g["next_cc"]:
        out += f'<div class="pager"><a href="#" data-x="{base}?range={rng}&cc={g["next_cc"]}">תאריכים ישנים יותר ›</a></div>'
    if cc:
        out += f'<div class="pager"><a href="#" data-x="{base}?range={rng}">« תאריכים חדשים</a></div>'
    return out


def tab_html(ctx, p, tab):
    if tab == "summary":
        return summary_html(ctx, p)
    if tab == "meds":
        return dx_meds_html(p, ctx)
    if tab == "labs":
        if ctx.get("view") == "reports":
            return list_tab(ctx, p, "labs") + (
                f'<div class="pager"><a href="#" data-x="/b/x/{p.pid}/tab/labs">« טבלה מצטברת</a></div>')
        return grid_tab(ctx, p)
    if tab in SECTIONS:
        return list_tab(ctx, p, tab)
    return None


def doc_body(ctx, p, d):
    s = ctx.split_doc(d)
    if s[0] == "img":
        return f'<div class="scan"><img src="/img/{s[1]}.png" alt="סריקה"></div>'
    out = f'<div class="doc" dir="auto">{E(s[1])}'
    if s[2] is not None:
        if ctx.level >= 3:
            out += f'</div><a href="#" class="more" data-x="/b/x/{p.pid}/tail/{d["doc_id"]}" data-t="self">הצג עוד</a>'
            return out
        out += (f'<span class="tail" hidden>{E(s[2])}</span></div><a href="#" class="more" '
                f'onclick="this.previousElementSibling.querySelector(\'.tail\').hidden=false;this.remove();return false">הצג עוד</a>')
        return out
    return out + "</div>"


def doc_head(d):
    return (f"<h2>{type_he(d)} – {fmt_date(d['date'])}</h2><div><small>{E(d['department'])}"
            f"{' · ' + E(d['author']) if d['author'] else ''}</small></div>")


def doc_fragment(ctx, p, d):
    back = ctx.get("back")
    bl = f'<div class="pager"><a href="#" data-x="{E(back)}">« חזרה לרשימה</a></div>' if back.startswith("/b/x/") else ""
    if ctx.level >= 3:
        body = f'<iframe src="/b/frame/{p.pid}/{d["doc_id"]}" style="width:100%;height:520px;border:1px solid #ccd"></iframe>'
    else:
        body = doc_body(ctx, p, d)
    return bl + doc_head(d) + body + mess.doc_notes(ctx, (p.pid, d["doc_id"]))


def frame_page(ctx, p, d):
    return resp(f"""<!DOCTYPE html><html dir="rtl" lang="he"><head><meta charset="utf-8"><style>{CSS}</style></head>
<body style="background:#fff;padding:8px"><div id="{ctx.U('content')}">{doc_body(ctx, p, d)}</div>
<script src="/static/sim.js"></script><script>
document.addEventListener('click',function(e){{var a=e.target.closest('a[data-x]');if(!a)return;e.preventDefault();
sx(a.getAttribute('data-x'),function(h){{a.previousElementSibling.append(h);a.remove();}});}});
</script></body></html>""")


# ---------------------------------------------------------------- level 0
def full_page(ctx, p):
    parts = [summary_html(ctx, p)]
    g = grid(ctx, p, "all", "", "", "B")
    parts.append(f'<h2>תוצאות מעבדה מצטברות</h2><div class="gridwrap"><table class="g"><thead>{grid_head_html(g)}</thead>'
                 f'<tbody>{grid_rows_html(ctx, g, "B")}</tbody></table></div>')
    for sec in SECTION_ORDER:
        parts.append(f"<h2>{SECTIONS[sec][0]}</h2>")
        for d in [d for d in p.docs if d["doc_type"] in SECTIONS[sec][1]]:
            parts.append(doc_head(d) + doc_body(ctx, p, d))
    return page(ctx, p.full_name, banner(p) + '<div class="content">' + "".join(parts) + "</div>")


def patient_page(ctx, p):
    if ctx.level == 0:
        return full_page(ctx, p)
    names = {"summary": "סיכום", "visits": "ביקורים", "labs": "מעבדה", "imaging": "הדמיה",
             "letters": "מכתבים", "meds": "תרופות"}
    tabs = "".join(f'<a href="#" class="tab{" on" if t == "summary" else ""}" data-x="/b/x/{p.pid}/tab/{t}">{n}</a>'
                   for t, n in names.items())
    body = (banner(p) + f'<div class="tabs">{tabs}</div><div class="content" id="{ctx.U("content")}">טוען…</div>')
    return page(ctx, p.full_name, body, f"sx('/b/x/{p.pid}/tab/summary',show);")


def search_page(ctx):
    q = ctx.get("q").strip()
    res = [p for p in ctx.cfg.patients.values()
           if not q or q in p.full_name or q in p.info["fake_id"]]
    rows = "".join(f'<tr><td><a href="/b/patient/{p.pid}">{E(p.full_name)}</a></td><td>{E(p.info["fake_id"])}</td>'
                   f'<td>{"נקבה" if p.info["sex"] == "F" else "זכר"}</td><td>{fmt_date(p.info["birth_date"])}</td></tr>'
                   for p in res)
    body = (f'<div class="content"><h2>חיפוש מטופל</h2><form method="get" action="/b/">'
            f'<input id="{ctx.U("q")}" name="q" value="{E(q)}" placeholder="שם או ת.ז."> <button>חפש</button></form>'
            f'<table class="g" style="margin-top:12px"><tr><th>שם</th><th>ת.ז.</th><th>מין</th><th>תאריך לידה</th></tr>{rows}</table></div>')
    return page(ctx, "חיפוש מטופל", body)


def handle(ctx: Ctx):
    parts = ctx.path.strip("/").split("/")[1:]       # after 'b'
    if not parts:
        return search_page(ctx)
    if parts[0] == "patient" and len(parts) == 2:
        p = get_patient(ctx, parts[1])
        return patient_page(ctx, p) if p else None
    if parts[0] == "x" and len(parts) >= 4:
        p = get_patient(ctx, parts[1])
        if not p:
            return None
        if parts[2] == "tab":
            h = tab_html(ctx, p, parts[3])
            return resp(h) if h is not None else None
        d = p.by_id.get(parts[3])
        if d and parts[2] == "doc":
            return resp(doc_fragment(ctx, p, d))
        if d and parts[2] == "tail":
            s = ctx.split_doc(d)
            return resp(s[2] or "", ctype="text/plain; charset=utf-8")
    if parts[0] == "frame" and len(parts) == 3:
        p = get_patient(ctx, parts[1])
        d = p.by_id.get(parts[2]) if p else None
        return frame_page(ctx, p, d) if d else None
    return None
