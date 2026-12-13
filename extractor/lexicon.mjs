// Lexicons for the rules extractor (plain data, no logic).
// Lab names: Hebrew + English, lower-case. Aliases are matched as the *suffix* of the text that precedes a
// number, so "CKD-EPI eGFR 41" matches "egfr". Longest alias wins ("hba1c" beats "hb").

export const LAB_ALIASES = {
  creatinine: ['קריאטינין', 'קראטינין', 'קריאטינין בסרום', 'creatinine', 'creat', 'cr', 'cre', 's-creat', 'serum creatinine', 'creatinine (serum)'],
  egfr: ['egfr', 'gfr', 'gfr (ckd-epi)', 'egfr (ckd-epi)', 'קצב סינון', 'קצב סינון גלומרולרי'],
  urea: ['אוריאה', 'אוריאה בדם', 'urea', 'urea (serum)'],
  sodium: ['נתרן', 'נתרן בסרום', 'na', 'na+', 'sodium'],
  potassium: ['אשלגן', 'k', 'k+', 'potassium'],
  bicarbonate: ['ביקרבונט', 'bicarbonate', 'bicarb', 'hco3', 'tco2', 'co2'],
  calcium: ['סידן', 'סידן כללי', 'ca', 'ca total', 'calcium'],
  phosphorus: ['זרחן', 'p', 'phos', 'phosphorus', 'phosphate'],
  albumin: ['אלבומין', 'albumin', 'alb'],
  pth: ['pth', 'ipth', 'pthi', 'פראטהורמון', 'פרתהורמון'],
  hemoglobin: ['המוגלובין', 'המוגלובין בדם', 'hb', 'hb.', 'hgb', 'hemoglobin'],
  wbc: ['wbc', 'לויקוציטים'],
  platelets: ['plt', 'platelets', 'טסיות'],
  hba1c: ['hba1c', 'a1c', 'המוגלובין מסוכרר'],
  glucose: ['glucose', 'glu', 'גלוקוז', 'גלוקוז בצום', 'סוכר בצום', 'סוכר'],
  uacr: ['uacr', 'acr', 'alb/cr ratio', 'יחס אלבומין/קריאטינין'],
  uric_acid: ['uric acid', 'ua', 'חומצה אורית', 'חומצת שתן'],
  ldl: ['ldl', 'ldl-c', 'כולסטרול ldl'],
  ferritin: ['ferritin', 'ferr', 'פריטין', 'פריטין בסרום'],
  tsat: ['tsat', 'transferrin sat.', 'transferrin sat', 'transferrin saturation', 'סטורציית טרנספרין'],
  crp: ['crp'],
  tacrolimus: ['tacrolimus level', 'fk level', 'רמת טקרולימוס', 'tacrolimus', 'fk'],
};

// canonical unit + conversion factor FROM written unit TO canonical: canon = written / div  (div = "per canonical")
// e.g. creatinine: 88.4 µmol/L per 1 mg/dL  -> canon = written / 88.4
export const CANON_UNIT = {
  creatinine: 'mg/dL', egfr: 'mL/min/1.73m2', urea: 'mg/dL', sodium: 'mmol/L', potassium: 'mmol/L', bicarbonate: 'mmol/L',
  calcium: 'mg/dL', phosphorus: 'mg/dL', albumin: 'g/dL', pth: 'pg/mL', hemoglobin: 'g/dL', wbc: 'K/µL', platelets: 'K/µL',
  hba1c: '%', glucose: 'mg/dL', uacr: 'mg/g', uric_acid: 'mg/dL', ldl: 'mg/dL', ferritin: 'ng/mL', tsat: '%', crp: 'mg/L',
  tacrolimus: 'ng/mL',
};
export const UNIT_DIV = {
  creatinine: { 'µmol/l': 88.4 }, urea: { 'mmol/l': 0.357 }, hemoglobin: { 'g/l': 10 }, albumin: { 'g/l': 10 },
  glucose: { 'mmol/l': 0.0555 }, calcium: { 'mmol/l': 0.2495 }, phosphorus: { 'mmol/l': 0.3229 }, pth: { 'pmol/l': 0.106 },
  uacr: { 'mg/mmol': 0.113 }, crp: { 'mg/dl': 0.1 }, sodium: { 'meq/l': 1 }, potassium: { 'meq/l': 1 },
};
// every written unit spelling -> normalised key (lower-case, µ as µ)
export const UNIT_SPELLINGS = [
  ['mg/dl', 'mg/dl'], ['מ"ג/ד"ל', 'mg/dl'], ['µmol/l', 'µmol/l'], ['umol/l', 'µmol/l'], ['mmol/l', 'mmol/l'], ['meq/l', 'meq/l'],
  ['g/dl', 'g/dl'], ["גר'/ד\"ל", 'g/dl'], ['g/l', 'g/l'], ['k/µl', 'k/µl'], ['k/ul', 'k/µl'], ['ng/ml', 'ng/ml'], ['pg/ml', 'pg/ml'],
  ['pmol/l', 'pmol/l'], ['mg/g', 'mg/g'], ['מ"ג/גרם', 'mg/g'], ['mg/mmol', 'mg/mmol'], ['mg/l', 'mg/l'],
  ['ml/min/1.73m2', 'ml/min/1.73m2'], ['%', '%'],
];
// plausibility fallback when a value is written with no unit (only where the two units differ by a lot)
export const PLAUSIBLE_RANGE = { creatinine: [0.2, 20], hemoglobin: [3, 25], albumin: [1, 8] };
// Values a lab can report at all, in the canonical unit (far wider than normal ranges: a sick patient's value must pass, a typo or a
// misread number must not). A value outside is never a lab row: it is shown as unrecognised, for a human to look at.
export const POSSIBLE_RANGE = {
  creatinine: [0.1, 30], egfr: [1, 200], urea: [1, 400], sodium: [95, 185], potassium: [1.2, 10], bicarbonate: [3, 55], calcium: [2, 20],
  phosphorus: [0.3, 20], albumin: [0.5, 7], pth: [1, 5000], hemoglobin: [2, 25], wbc: [0.05, 500], platelets: [1, 2500], hba1c: [3, 20],
  glucose: [10, 2500], uacr: [0, 60000], uric_acid: [0.3, 30], ldl: [5, 700], ferritin: [1, 100000], tsat: [1, 100], crp: [0, 800], tacrolimus: [0.1, 100],
};

export const MONTHS_HE = ['ינואר', 'פברואר', 'מרץ', 'אפריל', 'מאי', 'יוני', 'יולי', 'אוגוסט', 'ספטמבר', 'אוקטובר', 'נובמבר', 'דצמבר'];
export const MONTHS_EN = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];

// Event types: Hebrew history phrases (nephrology notes) and English discharge diagnoses (event documents).
// relevance is fixed per type (a clinical judgement written down once, easy for a reviewer to edit).
/** Phrase patterns must not depend on exactly one space between words: noise and line wrapping add spaces and line breaks.
 *  ws() works on pattern sources whose literal spaces are never inside a character class. */
export const ws = (src) => src.replace(/ +/g, '\\s+');
export const W = (re) => new RegExp(ws(re.source), re.flags);

export const EVENTS = {
  mva:             { rel: 'unrelated', he: 'תאונת דרכים', en: /MOTOR VEHICLE|תאונה חזיתית/i },
  sleeve:          { rel: 'unrelated', he: 'שרוול|קיצור קיבה', en: /SLEEVE GASTRECTOMY/i },
  rygb:            { rel: 'renal',     he: 'מעקף קיבה|Roux', en: /BYPASS|RYGB/i },
  cataract:        { rel: 'unrelated', he: 'קטרקט', en: /CATARACT/i },
  knee:            { rel: 'unrelated', he: 'החלפת מפרק ברך', en: /TKR|OSTEOARTHRITIS KNEE/i },
  hip_fracture:    { rel: 'unrelated', he: 'שבר צוואר ירך', en: /FRACTURE NECK OF FEMUR/i },
  appendectomy:    { rel: 'unrelated', he: 'תוספתן', en: /APPENDI/i },
  cholecystectomy: { rel: 'unrelated', he: 'כיס מרה', en: /CHOLECYSTECTOMY/i },
  covid:           { rel: 'unrelated', he: 'COVID', en: /COVID-19/i },
  bcc:             { rel: 'unrelated', he: 'BCC', en: /BASAL CELL/i },
  colonoscopy:     { rel: 'unrelated', he: 'קולונוסקופיה', en: /COLON POLYPS/i },
  dental:          { rel: 'unrelated', he: 'שתלים דנטליים', en: /DENTAL IMPLANT/i },
  hernia:          { rel: 'unrelated', he: 'בקע מפשעתי', en: /INGUINAL HERNIA/i },
  pneumonia_aki:   { rel: 'renal',     he: 'דלקת ריאות', en: /PNEUMONIA/i },
  urosepsis:       { rel: 'renal',     he: 'אורוספסיס', en: /UROSEPSIS/i },
  zoster:          { rel: 'related',   he: 'שלבקת חוגרת|הרפס זוסטר', en: /HERPES ZOSTER/i },
  new_af:          { rel: 'related',   he: 'פרפור פרוזדורים', en: /ATRIAL FIBRILLATION/i },
  gout_nsaid:      { rel: 'renal',     he: 'התקף גאוט', en: /GOUT FLARE/i },
  contrast_ct:     { rel: 'renal',     he: 'חומר ניגוד', en: /CONTRAST/i },
  dialysis_start:  { rel: 'renal',     he: 'בהמודיאליזה מאז', en: null },
};

// ICD-9 prefix -> relevance to a nephrology reader (used when a diagnosis has a code but is not in dx.json)
export const ICD_GROUPS = [
  [/^(585|586|582|583|581|403|404|791|V42\.0|V45\.1|788)/, 'renal'],
  [/^(250\.4|250\.0|401|274|272|276|285|588|V15)/, 'related'],
];
