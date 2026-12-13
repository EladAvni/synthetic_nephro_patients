// Classical role classifier, JS featurizer. Mirrors sklearn CountVectorizer(analyzer="char"/"word", binary, lowercase) + LR.
// Pure JS, no dependencies, no network. Returns probabilities over model.labels.
export function makeRole(model) {
  const labels = model.labels, K = labels.length;
  const d = (s) => s.replace(/\d/g, "#");
  const shape = (n) => n.replace(/\d/g, "#");
  function charGrams(text, lo, hi, table, acc) {
    const t = Array.from(text.toLowerCase().replace(/\s\s+/g, " "));   // sklearn _white_spaces = \s\s+ -> " "
    const seen = new Set();
    for (let n = lo; n <= hi; n++)
      for (let i = 0; i + n <= t.length; i++) {
        const g = t.slice(i, i + n).join("");
        if (seen.has(g)) continue; seen.add(g);
        const w = table[g]; if (w) for (let k = 0; k < K; k++) acc[k] += w[k];
      }
  }
  function proba(it) {
    const acc = model.intercept.slice();
    charGrams(Array.from(d(it.left)).slice(-model.window.left).join(""), model.left.n[0], model.left.n[1], model.left.w, acc);
    charGrams(Array.from(d(it.right)).slice(0, model.window.right).join(""), model.right.n[0], model.right.n[1], model.right.w, acc);
    const sh = "n" + shape(it.num) + (it.named ? " named" : " unnamed") + (it.hist ? " hist" : "");
    for (const tok of new Set(sh.toLowerCase().split(/\s+/).filter(Boolean))) { const w = model.shape.w[tok]; if (w) for (let k = 0; k < K; k++) acc[k] += w[k]; }
    const m = Math.max(...acc), e = acc.map((x) => Math.exp(x - m)), s = e.reduce((a, b) => a + b, 0);
    return e.map((x) => x / s);
  }
  // decision: demote-only. Never promotes. Returns {label, confidence, demote}
  function classify(it) {
    const p = proba(it), pn = p[labels.indexOf("QUALITATIVE")] + p[labels.indexOf("OTHER")];
    const best = p.indexOf(Math.max(...p));
    return { p, label: labels[best], confidence: p[best], demote: pn >= model.tau_demote };
  }
  return { proba, classify, labels };
}
