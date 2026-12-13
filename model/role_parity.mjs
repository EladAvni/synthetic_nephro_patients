import { readFileSync } from "node:fs";
import { makeRole } from "./bench-extension/role.js";
const model = JSON.parse(readFileSync(new URL("./export/role_classical.json", import.meta.url)));
const par = JSON.parse(readFileSync(new URL("./export/role_parity.json", import.meta.url)));
const R = makeRole(model); let maxd = 0, flips = 0;
for (const r of par.rows) { const p = R.proba(r); const d = Math.max(...p.map((x, i) => Math.abs(x - r.p[i]))); maxd = Math.max(maxd, d); if (p.indexOf(Math.max(...p)) !== r.p.indexOf(Math.max(...r.p))) flips++; }
console.log("rows", par.rows.length, "max |dp|", maxd.toFixed(5), "argmax flips", flips);
