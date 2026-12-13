// Display data for the organizer panel: Hebrew names, display order, generic reference ranges, drug-class and event labels.
// The reference ranges are generic adult ranges used ONLY to highlight a value; they are not clinical advice and are easy for a reviewer to edit.

export const LAB_ORDER = ['creatinine', 'egfr', 'urea', 'potassium', 'sodium', 'bicarbonate', 'calcium', 'phosphorus', 'pth', 'albumin', 'uacr',
  'hemoglobin', 'ferritin', 'tsat', 'wbc', 'platelets', 'hba1c', 'glucose', 'uric_acid', 'ldl', 'crp', 'tacrolimus'];

export const LAB_HE = {
  creatinine: 'קריאטינין', egfr: 'eGFR', urea: 'אוריאה', potassium: 'אשלגן', sodium: 'נתרן', bicarbonate: 'ביקרבונט', calcium: 'סידן', phosphorus: 'זרחן',
  pth: 'PTH', albumin: 'אלבומין', uacr: 'יחס אלבומין/קריאטינין (שתן)', hemoglobin: 'המוגלובין', ferritin: 'פריטין', tsat: 'TSAT', wbc: 'לויקוציטים',
  platelets: 'טסיות', hba1c: 'HbA1c', glucose: 'גלוקוז', uric_acid: 'חומצה אורית', ldl: 'LDL', crp: 'CRP', tacrolimus: 'טקרולימוס',
};

/** [low, high]; null = no bound on that side. */
export const REF = {
  creatinine: [0.6, 1.3], egfr: [60, null], urea: [10, 50], potassium: [3.5, 5.1], sodium: [135, 145], bicarbonate: [22, 29], calcium: [8.6, 10.3],
  phosphorus: [2.5, 4.5], pth: [15, 65], albumin: [3.5, 5.2], uacr: [null, 30], hemoglobin: [12, 17], ferritin: [30, 300], tsat: [20, 50], wbc: [4, 11],
  platelets: [150, 450], hba1c: [null, 5.7], glucose: [70, 100], uric_acid: [2.5, 7], ldl: [null, 100], crp: [null, 5], tacrolimus: [5, 15],
};

export const CLASS_HE = {
  nsaid: 'NSAID: עלול לפגוע בכליה', metformin: 'מטפורמין: להתאים לפי eGFR', acei_arb: 'ACEi/ARB', sglt2: 'SGLT2i', mra: 'MRA: מעלה אשלגן',
  k_raising: 'עלול להעלות אשלגן', renal_dose: 'מינון מותאם לתפקוד כלייתי',
};

export const EVENT_HE = {
  mva: 'תאונת דרכים', sleeve: 'ניתוח שרוול קיבה', rygb: 'מעקף קיבה', cataract: 'ניתוח קטרקט', knee: 'החלפת מפרק ברך', hip_fracture: 'שבר בצוואר הירך',
  appendectomy: 'כריתת תוספתן', cholecystectomy: 'כריתת כיס מרה', covid: 'COVID-19', bcc: 'כריתת BCC', colonoscopy: 'קולונוסקופיה', dental: 'שתלים דנטליים',
  hernia: 'בקע מפשעתי', pneumonia_aki: 'דלקת ריאות עם פגיעה כלייתית חריפה', urosepsis: 'אורוספסיס', zoster: 'שלבקת חוגרת', new_af: 'פרפור פרוזדורים חדש',
  gout_nsaid: 'התקף גאוט (טיפול ב-NSAID)', contrast_ct: 'CT עם חומר ניגוד', dialysis_start: 'תחילת דיאליזה',
};
/** short episodes: collapsed once older than the "acute events" threshold */
export const ACUTE = new Set(['pneumonia_aki', 'urosepsis', 'gout_nsaid', 'contrast_ct', 'zoster', 'covid']);

export const DOC_TYPE_HE = {
  nephrology_visit: 'ביקור נפרולוגי', lab_report: 'דוח מעבדה', discharge_letter: 'מכתב שחרור', imaging_report: 'הדמיה', family_doctor_note: 'רופא משפחה',
  ed_note: 'חדר מיון', clinic_note: 'מרפאה', unknown: 'מסמך',
};
