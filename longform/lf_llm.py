"""Qwen rewrite of the PROSE regions of a long-form letter (before pagination).

The letter is assembled exactly as in the deterministic set (same seed => same facts, tables, spans, copy-forward
blocks). Only four prose regions are handed to the model: the narrative course, the labs-with-comparisons paragraph,
the extra-findings paragraph, the serology line. Rules are enforced in code (check_region from the paraphrase
pipeline): same number tokens, every span text re-found by exact string search with the same count, '~' kept in
front of approximate values. A region that fails all attempts keeps its deterministic text (reported, not dropped:
dropping a letter would break the copy-forward chain of the patient).
"""
import random
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "paraphrase"))
from make_paraphrase import NUM, STYLES, ask, check_region, occ, prompt_for  # noqa: E402

from lf_common import FOREIGN_SCRIPT, TB  # noqa: E402
from proofread import judge  # noqa: E402


def mark_region(tb, name, n0, label_re=None, end=None):
    """Remember [start, end) of a rewritable paragraph (leading section label and trailing newlines excluded)."""
    txt = tb.text()[n0:tb.n if end is None else end]
    m = re.match(label_re, txt) if label_re else None
    start = n0 + (m.end() if m else 0)
    stop = n0 + len(txt.rstrip("\n"))
    if stop > start:
        tb.regions.append((name, start, stop))


def ranked_mapping(old, new, sp_in):
    """Fallback for repeated NUMERIC span texts with different annotations (e.g. K 4.1 now and 4.1 in August):
    safe only when the sequence of number tokens is unchanged, because then the k-th occurrence in the new text is
    still the k-th in the old text. Returns mapping or None."""
    if NUM.findall(old) != NUM.findall(new):
        return None
    mapping = {}
    for t in {s["text"] for s in sp_in}:
        o, n = occ(old, t), occ(new, t)
        if sum(1 for s in sp_in if s["text"] == t) > 1 and not t[:1].isdigit():
            return None                      # a repeated non-numeric text cannot be disambiguated by number order
        if len(o) != len(n):
            return None
        for i, s in enumerate(sp_in):
            if s["text"] == t:
                if s["start"] not in o:
                    return None
                mapping[i] = n[o.index(s["start"])]
    return mapping


@dataclass
class Rewriter:
    url: str
    model: str
    attempts: int = 3
    seed: int = 0
    proof: bool = True
    styles: tuple = field(default_factory=lambda: tuple(STYLES))

    def style_for(self, pid, vdate):
        return random.Random(f"{self.seed}|{pid}|{vdate}").choice(self.styles)

    def _one(self, style, old, sp_in):
        """-> (new text, mapping, reason, attempts). new text None if every attempt failed."""
        protected = list(dict.fromkeys(
            ("~" + s["text"]) if (s.get("approx") and s["start"] > 0 and old[s["start"] - 1] == "~") else s["text"]
            for s in sp_in))
        reason = "never answered"
        for attempt in range(1, self.attempts + 1):
            system, user = prompt_for(style, old, protected)
            try:
                cand = ask(self.url, self.model, system, user, 0.5 + 0.2 * (attempt - 1), 1400)
            except Exception as e:                      # server hiccup counts as a failed attempt
                reason = f"error:{str(e)[:60]}"
                continue
            cand = re.sub(r"^```\w*\n|\n```$", "", cand).strip()
            if FOREIGN_SCRIPT.search(cand):
                reason = "script"
                continue
            ok, reason, mapping = check_region(old, cand, sp_in)
            if not ok and reason.startswith("ambiguous"):
                mapping = ranked_mapping(old, cand, sp_in)
                ok, reason = (True, "ok") if mapping is not None else (False, reason)
            if ok:
                for i, s in enumerate(sp_in):          # the tilde of an approximate value must stay attached
                    if s.get("approx") and s["start"] > 0 and old[s["start"] - 1] == "~":
                        j = mapping[i]
                        if j == 0 or cand[j - 1] != "~":
                            ok, reason = False, "tilde"
                            break
            if ok and cand != old and self.proof:
                errs = judge(self.url, self.model, cand)
                if errs:
                    ok, reason = False, "garbled"
            if ok and cand != old:
                return cand, mapping, "ok", attempt
            if ok:
                reason = "unchanged"
        return None, None, reason, self.attempts

    def __call__(self, pid, vdate, tb):
        """-> (new TB, info). `tb.regions` = [(name, start, end)] in the letter body (pre-pagination)."""
        style = self.style_for(pid, vdate)
        text, spans = tb.text(), tb.spans
        done, info = [], []
        for (name, a, b) in sorted(tb.regions, key=lambda r: r[1]):
            if any(s["start"] < a < s["end"] or s["start"] < b < s["end"] for s in spans):
                info.append(dict(name=name, ok=False, reason="span straddles region", attempts=0))
                continue
            inside = [i for i, s in enumerate(spans) if a <= s["start"] and s["end"] <= b]
            sp_in = [{**spans[i], "start": spans[i]["start"] - a, "end": spans[i]["end"] - a} for i in inside]
            cand, mapping, reason, n = self._one(style, text[a:b], sp_in)
            info.append(dict(name=name, ok=cand is not None, reason=reason, attempts=n))
            if cand is not None:
                done.append((a, b, cand, inside, mapping))
        return self._assemble(text, spans, done), dict(style=style, regions=info)

    @staticmethod
    def _assemble(text, spans, done):
        out, pos, grow, new_start = [], 0, 0, {}
        for (a, b, cand, inside, mapping) in done:
            out += [text[pos:a], cand]
            for k, i in enumerate(inside):
                new_start[i] = a + grow + mapping[k]
            grow += len(cand) - (b - a)
            pos = b
        out.append(text[pos:])
        final = "".join(out)
        res = TB()
        res.parts, res.n = [final], len(final)
        for i, s in enumerate(spans):
            if i not in new_start:
                new_start[i] = s["start"] + sum(len(c) - (y - x) for (x, y, c, _, _) in done if y <= s["start"])
            n = dict(s)
            n["start"], n["end"] = new_start[i], new_start[i] + (s["end"] - s["start"])
            assert final[n["start"]:n["end"]] == s["text"], (s["text"], final[n["start"]:n["end"]])
            res.spans.append(n)
        res.regions = []
        return res
