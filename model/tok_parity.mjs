import { readFileSync } from "node:fs";
import { Tokenizer } from "./bench-extension/vendor/tokenizers.min.mjs";
const J = (p) => JSON.parse(readFileSync(new URL(p, import.meta.url)));
const ref = J("./export/e5/tok_parity.json"), cfg = J("./bench-extension/models/tokenizer_config.json");
for (const k of ["full", "pruned"]) {
  const tok = new Tokenizer(J(`./export/e5/tokenizer_${k}.json`), cfg); let bad = 0, first = null;
  ref.texts.forEach((t, i) => { const ids = Array.from(tok.encode("query: " + t).ids, Number); if (JSON.stringify(ids) !== JSON.stringify(ref[k][i])) { bad++; first ??= [t, ids, ref[k][i]]; } });
  console.log(k, "texts", ref.texts.length, "mismatch", bad, first ? JSON.stringify(first) : "");
}
