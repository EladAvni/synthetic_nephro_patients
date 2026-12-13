"""Skin C: "hybrid": accordion timeline, horizontally scrolled lab grid, modal viewer, opaque tokens."""
import mess
from common import (E, RANGES, SECTIONS, Ctx, count_docs, get_range, grid, grid_head_html, grid_rows_html,
                    list_docs, render_text_html, resp, type_he)
from data import SECTION_ORDER, fmt_date

CSS = """
body{margin:0;font-family:Verdana,Tahoma,sans-serif;font-size:13px;background:#f3efe6;color:#2b2b2b}
header{background:#5b3a29;color:#fff;padding:10px 20px}header a{color:#f1d9b5}
.pt{background:#fff8e8;border-bottom:2px solid #5b3a29;padding:10px 20px;display:flex;gap:26px;align-items:baseline}
.pt h1{font-size:19px;margin:0}main{padding:12px 20px}
.acc{margin-bottom:8px;border:1px solid #cbbfa9;background:#fff}.acc-h{background:#e8dcc3;padding:9px 14px;cursor:pointer;font-weight:bold}
.acc-h:before{content:'▸ '}.acc-h.open:before{content:'▾ '}.acc-b{padding:10px 14px}
ul.tl{list-style:none;margin:0;padding:0;border-right:3px solid #c9b48a}
ul.tl li{padding:6px 14px;position:relative;cursor:pointer}ul.tl li:hover{background:#f7f0df}
ul.tl li:before{content:'';position:absolute;right:-8px;top:12px;width:11px;height:11px;border-radius:50%;background:#8a5a2b}
ul.tl small{color:#777}.yr{font-weight:bold;margin:10px 0 2px;color:#5b3a29}
.scroller{overflow-x:auto;width:100%;border:1px solid #cbbfa9}table.g{border-collapse:collapse;font-size:12px}
table.g th,table.g td{border:1px solid #ddd2bb;padding:3px 7px;white-space:nowrap}
table.g tbody th{position:sticky;right:0;background:#fff8e8}.fl{color:#b00}.sentinel td,.sentinel{text-align:center;color:#999;height:22px}
#modal{position:fixed;inset:0;background:rgba(0,0,0,.45);display:flex;align-items:center;justify-content:center}
#modal[hidden]{display:none}.mbox{background:#fff;width:min(860px,92vw);max-height:88vh;overflow:auto;padding:16px;border:2px solid #5b3a29}
.modal-x{float:left;cursor:pointer;font-size:22px}.txt{background:#fbfaf6;border:1px solid #e0d8c6;padding:10px;line-height:1.55;font-family:'Courier New',monospace}
.scan img{max-width:100%}.pg a{margin-left:14px;cursor:pointer;color:#7a3e00;text-decoration:underline}.err{color:#a00}
"""

JS = r"""
var TOK='@@tok@@';
function ld(box,h){box.innerHTML=h;box.querySelectorAll('[data-lazy]').forEach(function(l){lazyInit(l,l.getAttribute('data-lazy'));});}
function fromGo(b,base){var box=b.closest('.acc-b');sx(base+(base.indexOf('?')<0?'?':'&')+'from='+encodeURIComponent(b.previousElementSibling.value),function(x){ld(box,x);});}
function toggle(h){var b=h.nextElementSibling;
 if(!b.hidden){b.hidden=true;h.classList.remove('open');return;}
 b.hidden=false;h.classList.add('open');
 var u=h.getAttribute('data-url'); if(u&&!b.getAttribute('data-done')){b.setAttribute('data-done','1');b.textContent='טוען…';sx(u,function(t){ld(b,t);});}}
document.addEventListener('click',function(e){
 var t=e.target.closest('[data-tail]'); if(t){sx(t.getAttribute('data-tail'),function(h){t.previousElementSibling.append(h);t.remove();});return;}
 var h=e.target.closest('.acc-h'); if(h){toggle(h);return;}
 var ev=e.target.closest('[data-doc]'); if(ev){var m=document.getElementById('@@mbody@@');document.getElementById('@@modal@@').hidden=false;m.textContent='טוען…';
   sx('/c/x/'+TOK+'/doc/'+ev.getAttribute('data-doc'),function(x){m.innerHTML=x;});return;}
 if(e.target.closest('.modal-x')){document.getElementById('@@modal@@').hidden=true;return;}
 var a=e.target.closest('[data-x]'); if(a){var box=a.closest('.acc-b');sx(a.getAttribute('data-x'),function(x){ld(box,x);});}});
document.addEventListener('change',function(e){var s=e.target;
 if(s.matches&&s.matches('select[data-xs]')){var box=s.closest('.acc-b');sx(s.getAttribute('data-xs')+s.value,function(x){ld(box,x);});}});
var f=document.querySelector('.acc-h'); if(f&&f.getAttribute('data-url')) toggle(f);
"""


def page(ctx, title, body, js=""):
    return resp(f"""<!DOCTYPE html><html dir="rtl" lang="he"><head><meta charset="utf-8"><title>{E(title)}</title>
<style>{CSS}</style></head><body><header><b>מערכת רשומה רפואית</b> &nbsp; <a href="/c/">חיפוש מטופל</a></header>
{mess.banner(ctx)}{body}{mess.decor(ctx, ctx.path)}<script src="/static/sim.js"></script><script>{ctx.tpl(js)}</script></body></html>""")


def tok_patient(ctx, tok):
    pid = ctx.sess.resolve(tok, "pt")
    p = ctx.cfg.patients.get(pid) if pid else None
    if p:
        ctx.pid = pid
    return p


def banner(p):
    i = p.info
    return (f'<div class="pt"><h1>{E(p.full_name)}</h1><span>ת.ז. {E(i["fake_id"])}</span>'
            f'<span>{"נקבה" if i["sex"] == "F" else "זכר"}, גיל {p.age}</span><span>נולד/ה {fmt_date(i["birth_date"])}</span></div>')


def dx_meds(p, ctx=None):
    if ctx is not None and ctx.mess >= 2:
        asof = fmt_date(p.meds_doc["date"]) if p.meds_doc else ""
        return f"<b>אבחנות</b>{mess.dx_block(ctx, p)}<br><b>תרופות קבועות (נכון ל-{asof})</b>{mess.meds_block(ctx, p)}"
    dx = "".join(f"<li>{E(d['code'])} – <span dir='ltr'>{E(d['name'])}</span></li>" for d in p.dx)
    meds = "".join(f"<li><span dir='ltr'>{E(m['name'])}</span> · {E(m['dose'])} · {E(m['freq'])}</li>" for m in p.meds)
    asof = fmt_date(p.meds_doc["date"]) if p.meds_doc else ""
    return f"<b>אבחנות</b><ul>{dx}</ul><b>תרופות קבועות (נכון ל-{asof})</b><ul>{meds}</ul>"


def doc_body(ctx, p, d, ptok, dtok):
    s = ctx.split_doc(d)
    if s[0] == "img":
        return f'<div class="scan"><img src="/img/{s[1]}.png" alt=""></div>'
    out = f'<div class="txt" dir="auto">{render_text_html(s[1], "br")}'
    if s[2] is None:
        return out + "</div>"
    if ctx.level >= 3:
        return out + f'</div><a data-tail="/c/x/{ptok}/tail/{dtok}" style="cursor:pointer;color:#7a3e00">הצג עוד</a>'
    return (out + f'<span hidden>{render_text_html(s[2], "br")}</span></div><a style="cursor:pointer;color:#7a3e00" '
            f'onclick="this.previousElementSibling.querySelector(\'span\').hidden=false;this.remove()">הצג עוד</a>')


def doc_title(d):
    return f"<h3>{type_he(d)} – {fmt_date(d['date'])}</h3><small>{E(d['department'])} {E(d['author'] or '')}</small>"


def timeline(ctx, p, sec, ptok, rng, after, items):
    out, year = "", None
    for d in items:
        y = d["date"][:4]
        if y != year:
            year = y
            out += f'<li class="yr" style="cursor:default">{y}</li>'
        if ctx.mess >= 2:
            inner = mess.row_inner(ctx, (d["doc_id"],), "<span>", "</span>", fmt_date(d["date"]), d["department"],
                                   type_he(d), d["author"])
            out += f'<li data-doc="{ctx.sess.mint("doc", d["doc_id"])}">{mess.stray(ctx, (d["doc_id"],))}{inner}</li>'
        else:
            out += (f'<li data-doc="{ctx.sess.mint("doc", d["doc_id"])}">{fmt_date(d["date"])} · {type_he(d)} '
                    f'<small>{E(d["department"])} {E(d["author"] or "")}</small></li>')
        out += mess.comment_after(ctx, (p.pid, d["doc_id"]), lambda cm: f'<li style="cursor:default">{cm}</li>')
    return out


def range_select(base, rng, ctx=None):
    if ctx is not None and ctx.mess >= 3:
        w = mess.range_widget(ctx, "C", base, rng)
        if w:
            return w
    sep = "&" if "?" in base else "?"
    opts = "".join(f'<option value="{k}"{" selected" if k == rng else ""}>{E(t)}</option>' for k, t, _ in RANGES)
    return f'<div>תקופה: <select data-xs="{base}{sep}range=">{opts}</select></div>'


def panel_list(ctx, p, ptok, sec):
    rng, after = get_range(ctx), ctx.get("after")
    base = f"/c/x/{ptok}/panel/{sec}"
    items, nxt = list_docs(ctx, p, sec, rng, after)
    rows = timeline(ctx, p, sec, ptok, rng, after, items)
    if ctx.get("more"):
        return rows + (f'<li class="sentinel" data-next="{nxt}">טוען…</li>' if nxt else "")
    out = range_select(base, rng, ctx) if ctx.level >= 2 else ""
    lazy = ctx.level >= 3
    attr = f' data-lazy="{base}?range={rng}&more=1"' if lazy else ""
    sent = f'<li class="sentinel" data-next="{nxt}">טוען…</li>' if (lazy and nxt) else ""
    out += f'<ul class="tl"{attr}>{rows or "<li>אין מסמכים בתקופה זו</li>"}{sent}</ul>'
    if ctx.level >= 2 and not lazy:
        pg = (f'<a data-x="{base}?range={rng}">« לראשונה</a>' if after else "") + \
             (f'<a data-x="{base}?range={rng}&after={nxt}">הבא ›</a>' if nxt else "")
        out += f'<div class="pg">{pg}</div>'
    return out


def panel_grid(ctx, p, ptok):
    rng, rc = get_range(ctx), ctx.get("after")
    base = f"/c/x/{ptok}/panel/labgrid"
    g = grid(ctx, p, rng, "", rc, "C")
    rows = grid_rows_html(ctx, g, "C")
    if ctx.get("more"):
        return rows
    attr = f' data-lazy="{base}?range={rng}&more=1"' if ctx.level >= 3 else ""
    out = range_select(base, rng, ctx) if ctx.level >= 2 else ""
    return out + (f'<div class="scroller"><table class="g"><thead>{grid_head_html(g)}</thead>'
                  f'<tbody{attr}>{rows}</tbody></table></div>')


PANELS = [("visits", "ביקורים וסיכומים"), ("labgrid", "מעבדה – טבלה מצטברת"), ("labs", "דוחות מעבדה"),
          ("imaging", "הדמיה"), ("letters", "מכתבי שחרור"), ("meds", "תרופות ואבחנות")]


def panel_html(ctx, p, ptok, name):
    if name == "labgrid":
        return panel_grid(ctx, p, ptok)
    if name == "meds":
        return dx_meds(p, ctx)
    if name in SECTIONS:
        return panel_list(ctx, p, ptok, name)
    return None


def patient_page(ctx, p, ptok):
    if ctx.level == 0:
        parts = [dx_meds(p, ctx)]
        g = grid(ctx, p, "all", "", "", "C")
        parts.append(f'<h3>מעבדה מצטברת</h3><div class="scroller"><table class="g"><thead>{grid_head_html(g)}</thead>'
                     f'<tbody>{grid_rows_html(ctx, g, "C")}</tbody></table></div>')
        for sec in SECTION_ORDER:
            parts.append(f"<h3>{SECTIONS[sec][0]}</h3>")
            for d in [d for d in p.docs if d["doc_type"] in SECTIONS[sec][1]]:
                parts.append(doc_title(d) + doc_body(ctx, p, d, ptok, ctx.sess.mint("doc", d["doc_id"])))
        return page(ctx, p.full_name, banner(p) + "<main>" + "".join(parts) + "</main>")
    accs = []
    for name, title in PANELS:
        n = count_docs(p, name) if name in SECTIONS else ""
        cnt = f" ({n})" if n != "" else ""
        if ctx.level >= 2:
            accs.append(f'<section class="acc"><div class="acc-h" data-url="/c/x/{ptok}/panel/{name}">{title}{cnt}</div>'
                        f'<div class="acc-b" hidden></div></section>')
        else:                                           # level 1: content already in the DOM, just collapsed
            accs.append(f'<section class="acc"><div class="acc-h">{title}{cnt}</div>'
                        f'<div class="acc-b" hidden>{panel_html(ctx, p, ptok, name)}</div></section>')
    modal = (f'<div id="{ctx.U("modal")}" hidden><div class="mbox"><span class="modal-x">×</span>'
             f'<div id="{ctx.U("mbody")}"></div></div></div>')
    js = JS.replace("@@tok@@", ptok)
    return page(ctx, p.full_name, banner(p) + "<main>" + "".join(accs) + "</main>" + modal, js)


def doc_fragment(ctx, p, d, ptok, dtok):
    if ctx.level >= 3:
        return doc_title(d) + f'<iframe src="/c/f/{ptok}/{dtok}" style="width:100%;height:480px;border:1px solid #ccc"></iframe>'
    return doc_title(d) + doc_body(ctx, p, d, ptok, dtok) + mess.doc_notes(ctx, (p.pid, d["doc_id"]))


def frame_page(ctx, p, d, ptok, dtok):
    return resp(f"""<!DOCTYPE html><html dir="rtl" lang="he"><head><meta charset="utf-8"><style>{CSS}</style></head>
<body style="background:#fff;padding:8px">{doc_body(ctx, p, d, ptok, dtok)}<script src="/static/sim.js"></script><script>
document.addEventListener('click',function(e){{var t=e.target.closest('[data-tail]');if(!t)return;
sx(t.getAttribute('data-tail'),function(h){{t.previousElementSibling.append(h);t.remove();}});}});</script></body></html>""")


def search_page(ctx):
    q = ctx.get("q").strip()
    res = [p for p in ctx.cfg.patients.values() if not q or q in p.full_name or q in p.info["fake_id"]]
    rows = "".join(f'<li><a href="/c/p/{ctx.sess.mint("pt", p.pid)}">{E(p.full_name)}</a> · {E(p.info["fake_id"])} · '
                   f'{fmt_date(p.info["birth_date"])}</li>' for p in res)
    return page(ctx, "חיפוש מטופל", f'<main><h2>חיפוש מטופל</h2><form method="get" action="/c/">'
                f'<input name="q" id="{ctx.U("q")}" value="{E(q)}" placeholder="שם או ת.ז."> <button>חפש</button></form><ul>{rows}</ul></main>')


def handle(ctx: Ctx):
    parts = ctx.path.strip("/").split("/")[1:]
    if not parts:
        return search_page(ctx)
    if parts[0] == "p" and len(parts) == 2:
        p = tok_patient(ctx, parts[1])
        return patient_page(ctx, p, parts[1]) if p else resp("<h1>הפניה לא תקפה (פג תוקף ההפעלה)</h1>", 410)
    if parts[0] in ("x", "f") and len(parts) >= 4:
        p = tok_patient(ctx, parts[1])
        if not p:
            return resp("expired", 410, "text/plain")
        if parts[2] == "panel":
            h = panel_html(ctx, p, parts[1], parts[3])
            return resp(h) if h is not None else None
        did = ctx.sess.resolve(parts[3], "doc")
        d = p.by_id.get(did) if did else None
        if not d:
            return None
        if parts[0] == "f":
            return frame_page(ctx, p, d, parts[1], parts[3])
        if parts[2] == "doc":
            return resp(doc_fragment(ctx, p, d, parts[1], parts[3]))
        if parts[2] == "tail":
            return resp(ctx.split_doc(d)[2] or "", ctype="text/plain; charset=utf-8")
    if parts[0] == "f" and len(parts) == 3:
        p = tok_patient(ctx, parts[1])
        did = ctx.sess.resolve(parts[2], "doc")
        d = p.by_id.get(did) if p and did else None
        return frame_page(ctx, p, d, parts[1], parts[2]) if d else None
    return None
