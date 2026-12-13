# Long-form letters: report

New set `patients_longform/`: 40 patients, seed 6161, 285 long-form letters (one per nephrology visit; lab reports, imaging, discharge letters and clinic notes of the same patients are the standard ones). `patients/` and `patients_paraphrase/` are unchanged. Same `patient.json` schema; `ground_truth` gains `qualitative_findings`, `negated_findings`, `ordered_tests`, `titers`, `dose_events`, `undated_baselines`; medications gain `dose_history`.

## Counts per new label

| Label | Spans | Distinct gt_ref (per patient) | Letters containing it | Copy-forward spans | What |
|---|---|---|---|---|---|
| QUALITATIVE | 589 | 589 | 285 / 285 | 0 | 'phosphorus normal', 'magnesium normal 2.4' (never a numeric lab; the 2.4 is kept as `numeric_mentioned`) |
| NEGATED_FINDING | 764 | 737 | 285 / 285 | 7 | 'no monoclonal peak detected', 'no recent urine dipstick', 'no iron deficiency', ... |
| ORDERED_TEST | 1648 | 1648 | 285 / 285 | 0 | lab names inside 'labs before next visit: ...' (never LAB_NAME / lab ground truth) |
| TITER | 1003 | 287 | 270 / 285 | 225 | serology titers '1:80' and the protein/creatinine ratio, each with its date |
| DOSE_EVENT | 286 | 226 | 151 / 285 | 0 | administration dates in the medication table / narrative, and dose changes in the recommendations |

All copy-forward spans (every label, e.g. DIAGNOSIS, EVENT, DOSE, TITER): 4068. A copy carries the same `gt_ref` as the original mention and `is_copy_forward: true`; a DOSE span whose text differs from the current dose also has `stale: true`. Ground-truth entries (one per gt_ref, listing all mentions): qualitative_findings 589, negated_findings 737, ordered_tests 1648, titers 287, dose_events 226.

## Feature coverage (letters that contain it)

| Feature | Letters | Detail |
|---|---|---|
| 1 paged layout, header strip on every page | 285 / 285 | pages per letter: {2: 105, 3: 180} |
| 2 copy-forward background | 245 / 285 | copied twice in one letter: 116; with a stale dose: 72 |
| 3 dense narrative with ~values / ranges | 285 / 285 | ~value spans 76, range spans 154, treatment-linked 16 letters |
| 4 labs with comparisons | 251 / 285 | undated 'baseline ~N' values 165 |
| 5 qualitative / negated | 285 / 285 |  |
| 6 ORDERED_TEST lists | 285 / 285 |  |
| 7 medication table with administration dates | 70 / 285 | warning lines 344, partial/blank dose rows 541 |
| 8 titers and ratios | 270 / 285 |  |
| 9 mixed Hebrew/English and lowercase codes | 219 / 285 | 'ckd-<stage>-aN' 107, 'anti-mpo' 21, 'ace i' 178 |
| 10 'הוראות ומדדים' vitals table | 285 / 285 |  |

## Three full example letters

Raw text as stored (a form feed between pages is shown as `<FF>`). The annotation of each letter is in `patient.json` (`spans`).

### Example 1: P028 · P028-D027 · 2026-01-05 · 3 pages · anca

```
המרכז הרפואי "גליל-ים" (סימולציה)
שם יחידה: מרפאה נפרולוגית
שם: נסים גבאי | ת.ז.: 000103247 (פיקטיבי) | גיל: 63 | מין: זכר
תאריך: 05/01/2026 שעה: 11:40 | מספר ביקור: 49423382
------------------------------------------------------------
[תקציר]
ברקע: ANCA vasculitis (anti-MPO) עם מעורבות כלייתית שאובחנה לפני כ-7 שנים. בנוסף
benign prostatic hyperplasia, acute ischemic stroke (cva) - s/p, essential hypertension. ברקע גם
כריתת כיס מרה לפרוסקופית ב-1995; שתלים דנטליים ב-2009; שבר צוואר ירך ימין לאחר נפילה ב-2015;
תיקון בקע מפשעתי ב-2024. מטופל/ת ב-amlodipine 2.5 mg, atorvastatin 20 mg, prednisone 9.5 mg.
ממצא קודם: p-ANCA חיובי 1:320 ב-11/10/2024. 
[סוף תקציר]

אבחנות:
קוד      | אבחנה
447.6    | ANCA-ASSOCIATED VASCULITIS
600.00   | BENIGN PROSTATIC HYPERPLASIA
585.3    | CHRONIC KIDNEY DISEASE (CKD)
272.4    | HYPERLIPIDEMIA
401.9    | ESSENTIAL HYPERTENSION
311      | DEPRESSION
434.91   | ACUTE ISCHEMIC STROKE (CVA) - S/P

תרופות ומתן תרופות:
  תרופה | מינון | תדירות | תאריכי מתן
  NORVASC TAB 5 mg   2.5 mg   1X1 ביום
  MICROPIRIN TAB 75 mg   75 mg   1X1 ביום
  LIPITOR TAB 20 mg   40 mg   1X1 בערב
  AVACOPAN CAP 10 mg   30 mg   2X1 ביום
  CIPRALEX TAB 10 mg   10 mg   1X1 ביום
  NEXIUM TAB 20 mg   mg   1X1 ביום
— עמוד 1 מתוך 3 —
<FF>המרכז הרפואי "גליל-ים" (סימולציה)
שם יחידה: מרפאה נפרולוגית
שם: נסים גבאי | ת.ז.: 000103247 (פיקטיבי) | גיל: 63 | מין: זכר
תאריך: 05/01/2026 שעה: 11:40 | מספר ביקור: 49423382
------------------------------------------------------------
  NEURONTIN CAP 100 mg   mg   1X1 בערב
      !! dose by renal function!
  PREDNISONE TAB 5 mg P.O      1X1 ביום
  TRITACE TAB 2.5 mg   5 mg   1X1 ביום
  RITUXIMAB I.V   500 mg   לפי פרוטוקול   19.09.25, 03.10.25, 20.03.25 03.04.25
  OMNIC OCAS 0.4 mg   0.4 mg   1X1 בערב
      !! high fall risk
  RESPRIM FORTE TAB 160/800 mg   1 tab   3 פעמים בשבוע
  VITAMIN D3 TAB 50,000 IU   50,000 IU   פעם בשבוע

הוראות ומדדים
תאריך ושעה        | קטגוריה       | ערך
05/01/2026 08:05 | לחץ דם        | 148/84
05/01/2026 08:05 | דופק          | 92
05/01/2026 08:05 | משקל          | 91
05/01/2026 08:05 | סטורציה       | 98%
24/12/2025 12:00 | לחץ דם (בית)  | 152/91

דיון:
ביקור מעקב. 

Currently: קוצר נשימה במאמץ בינוני, ללא כאבים בחזה.

מהלך: הcreatinine היה 2.12 באוגוסט 2024, עלה ל-~2.5 בסביבות 30/01 (לאחר מנת ריטוקסימאב במרץ),
ואז ירד בהדרגה ל-~2.1-2.2 בספטמבר–נובמבר 2025, וכעת יציב ב-2.14.

— עמוד 2 מתוך 3 —
<FF>המרכז הרפואי "גליל-ים" (סימולציה)
שם יחידה: מרפאה נפרולוגית
שם: נסים גבאי | ת.ז.: 000103247 (פיקטיבי) | גיל: 63 | מין: זכר
תאריך: 05/01/2026 שעה: 11:40 | מספר ביקור: 49423382
------------------------------------------------------------
Labs Dec 2025: Hb:13.3 g/dL (13.3 ב30/10/2025, 13.0 בנובמבר, 13.3 בספטמבר, baseline ~12 לפני
כן), יחס אלבומין/קריאטינין 456 מ"ג/גרם (376 באוקטובר, 504 ב 20/11/2025, 380 בספטמבר), נתרן:136
mmol/L, פריטין:140, אשלגן: 4.5 (4.6 באוקטובר, 4.5 בנובמבר).

בנוסף: ללא הידרונפרוזיס, no iron deficiency. b12 normal.

סרולוגיה: p-ANCA חיובי 1:320 ב-11/10/2024, 1:320 ב-08/03/2024; anti-mpo חיובי 1:160
ב-23/03/2024, 1:320 ב-26/09/2023.
protein/creatinine ratio 0.73 mg/mg (19/12/2025)

לסיכום, ckd-iiib-a3 על רקע ANCA vasculitis (anti-MPO) עם מעורבות כלייתית. המשך ace i.

המלצות:
** להעלות ramipril ל-10 mg
** ייעוץ דיאטנית מומחית לאי ספיקת כליות
** labs before next visit: PTH, אלבומין, ליפידים, תפקודי כליות
** ביקור חוזר בעוד 3 חודשים

נרשם ע"י: ד"ר מ. אלון, מרפאה נפרולוגית
— עמוד 3 מתוך 3 —
```

### Example 2: P003 · P003-D031 · 2026-11-09 · 3 pages · anca

```
המרכז הרפואי "גליל-ים" (סימולציה)
שם יחידה: מרפאה נפרולוגית
שם: לודמילה שפירא | ת.ז.: 000568284 (פיקטיבי) | גיל: 75 | מין: נקבה
תאריך: 09/11/2026 שעה: 14:53 | מספר ביקור: 48522633
------------------------------------------------------------
[תקציר]
רקע כולל ANCA vasculitis (anti-MPO) עם מעורבות כלייתית שאובחנה לפני כ-8 שנים. בנוסף
coronary artery disease, s/p pci, gout. ברקע גם שתלים דנטליים ב-1999;
ניתוח קטרקט עין ימין ב-2014; ניתוח קיצור קיבה (שרוול) ב-2021, ירידה של כ-40 ק"ג;
COVID-19 קל ב-2021. מטופל/ת ב-allopurinol 100 mg, amlodipine 2.5 mg, atorvastatin 10 mg.
סרולוגיה לאחרונה: p-ANCA חיובי 1:640 במאי 2022. 
[סוף תקציר]

אבחנות:
קוד      | אבחנה
414.01   | CORONARY ARTERY DISEASE, S/P PCI
274.9    | GOUT
447.6    | ANCA-ASSOCIATED VASCULITIS
272.4    | HYPERLIPIDEMIA
427.31   | ATRIAL FIBRILLATION
401.9    | ESSENTIAL HYPERTENSION
585.9    | CHRONIC KIDNEY DISEASE (CKD)

תרופות ומתן תרופות:
  תרופה | מינון | תדירות | תאריכי מתן
  ONE-ALPHA CAP 0.25 mcg      1X1 ביום
  ZYLOL TAB 100 mg   100 mg   1X1 ביום
      !! dose by renal function!
  NORVASC TAB 5 mg   2.5 mg   1X1 ביום
  ELIQUIS TAB 5 mg   5 mg   2X1 ביום
      !! high fall risk
  MICROPIRIN TAB 75 mg   75 mg   1X1 ביום
  LIPITOR TAB 20 mg   10 mg   1X1 בערב
  AVACOPAN CAP 10 mg   30 mg   2X1 ביום
— Page 1 of 3 —
<FF>המרכז הרפואי "גליל-ים" (סימולציה)
שם יחידה: מרפאה נפרולוגית
שם: לודמילה שפירא | ת.ז.: 000568284 (פיקטיבי) | גיל: 75 | מין: נקבה
תאריך: 09/11/2026 שעה: 14:53 | מספר ביקור: 48522633
------------------------------------------------------------
  VITAMIN B12 1000 mcg   1000 mcg   1X1 ביום
  CARDILOC TAB 5 mg   5 mg   1X1 ביום
  ARANESP 40 mcg   40 mcg   פעם בשבועיים SC   17.09.26 29.10.26, 01.10.26, 15.10.26
  NEXIUM TAB 20 mg   mg   1X1 ביום
  NEURONTIN CAP 100 mg   100 mg   1X1 בערב
      !! high fall risk
  PREDNISONE TAB 5 mg P.O   15 mg   1X1 ביום
  TRITACE TAB 2.5 mg   5 mg   1X1 ביום
  RITUXIMAB I.V   500 mg   לפי פרוטוקול   23.3.26, 22.9.26, 6.4.26 6.10.26
      !! dose by renal function!
  CRESTOR TAB 10 mg      1X1 בערב
  RESPRIM FORTE TAB 160/800 mg   1 tab   3 פעמים בשבוע
  VITAMIN D3 TAB 50,000 IU   50,000 IU   פעם בשבוע

הוראות ומדדים
תאריך ושעה        | קטגוריה       | ערך
09/11/2026 08:33 | לחץ דם        | 168/87
09/11/2026 08:33 | דופק          | 76
09/11/2026 08:33 | משקל          | 76
30/10/2026 20:19 | לחץ דם (בית)  | 125/95

דיון:
ביקור מעקב. 

כעת גרד בעור לסירוגין.

מהלך: הקריאטינין היה 2.94 ב-23/06/2025, ובהמשך ~3-3.2 ביולי–אפריל 2026, וכעת עולה שוב ל-3.51
(eGFR (CKD-EPI)-13).

— Page 2 of 3 —
<FF>המרכז הרפואי "גליל-ים" (סימולציה)
שם יחידה: מרפאה נפרולוגית
שם: לודמילה שפירא | ת.ז.: 000568284 (פיקטיבי) | גיל: 75 | מין: נקבה
תאריך: 09/11/2026 שעה: 14:53 | מספר ביקור: 48522633
------------------------------------------------------------
מעבדה אחרונה 2026-11-04: Hb. 10.4 (10.2 בSep 2025, baseline ~11 לפני כן), אשלגן-5.1 (5.4
לפני כשנה, 5.4 ב 29/04), סטורציית טרנספרין 23 %; נתרן: 139 mmol/L, Ca total:8.7; gfr 13 (16
ב-29.09.25, 15 באפריל).

ממצאים נוספים: no edema; זרחן תקין. no hydronephrosis.

סרולוגיה: p-ANCA חיובי 1:640 במאי 2022, 1:1280 ב-07/11/2021; anti-mpo חיובי 1:160 ב-11/03/2022,
1:160 בנובמבר 2021.

לסיכום, ckd-v-a3 על רקע ANCA vasculitis (anti-MPO) עם מעורבות כלייתית. המשך מעקב ב-Hb
ובאלקטרוליטים.

המלצות:
** להפחית darbepoetin alfa ל-30 mcg
** להעלות allopurinol ל-200 mg
** ייעוץ דיאטנית מומחית לאי ספיקת כליות
** בדיקות לפני ביקור הבא: TSH, vitamin D, ליפידים, תפקודי כליות, B12, סידן, אלקטרוליטים
** ביקור חוזר בעוד 2 חודשים

נרשם ע"י: ד"ר ר. חסון, מרפאה נפרולוגית
— Page 3 of 3 —
```

### Example 3: P027 · P027-D011 · 2022-02-09 · 3 pages · diabetic

```
המרכז הרפואי "גליל-ים" (סימולציה)
שם יחידה: מרפאה נפרולוגית
שם: משה כהן | ת.ז.: 000812250 (פיקטיבי) | גיל: 80 | מין: זכר
תאריך: 09/02/2022 שעה: 13:20 | מספר ביקור: 47795211
------------------------------------------------------------
[תקציר]
ברקע: נפרופתיה סוכרתית שאובחנה לפני כ-5 שנים. בנוסף chronic obstructive pulmonary disease,
glaucoma, obstructive sleep apnea. היסטוריה: ניתוח קיצור קיבה (שרוול) ב-2020, ירידה של כ-39 ק"ג;
COVID-19 קל ב-2021. טיפול נוכחי: amlodipine 5 mg, atorvastatin 20 mg, ramipril 2.5 mg. ממצא
קודם: p-ANCA שלילי/גבולי 1:20 ב-08/01/2022. 
[סוף תקציר]

אבחנות:
קוד      | אבחנה
585.4    | CHRONIC KIDNEY DISEASE (CKD)
427.31   | ATRIAL FIBRILLATION
250.40   | DM2 WITH RENAL MANIFESTATIONS
327.23   | OBSTRUCTIVE SLEEP APNEA
250.00   | DIABETES MELLITUS TYPE 2
414.01   | CORONARY ARTERY DISEASE, S/P PCI
401.9    | ESSENTIAL HYPERTENSION
496      | CHRONIC OBSTRUCTIVE PULMONARY DISEASE
365.9    | GLAUCOMA

תרופות ומתן תרופות:
  תרופה | מינון | תדירות | תאריכי מתן
  NORVASC TAB 5 mg   5 mg   1X1 ביום
  ELIQUIS TAB 5 mg      2X1 ביום
      !! high fall risk
  MICROPIRIN TAB 75 mg   75 mg   1X1 ביום
  LIPITOR TAB 20 mg   20 mg   1X1 בערב
  VITAMIN B12 1000 mcg   1000 mcg   1X1 ביום
  CARDILOC TAB 5 mg   5 mg   1X1 ביום
  JARDIANCE TAB 10 mg      1X1 ביום
  LANTUS SOLOSTAR      1X1 בערב
  XALATAN EYE DROPS   טיפה   1X1 בערב
  TRITACE TAB 2.5 mg   1.25 mg   1X1 ביום
  CRESTOR TAB 10 mg   10 mg   1X1 בערב
— Page 1 of 3 —
<FF>המרכז הרפואי "גליל-ים" (סימולציה)
שם יחידה: מרפאה נפרולוגית
שם: משה כהן | ת.ז.: 000812250 (פיקטיבי) | גיל: 80 | מין: זכר
תאריך: 09/02/2022 שעה: 13:20 | מספר ביקור: 47795211
------------------------------------------------------------
  SPIRIVA RESPIMAT   2 שאיפות   1X1 ביום
  FERINJECT 500 mg IV   mg   חד פעמי   21.01.22

הוראות ומדדים
תאריך ושעה        | קטגוריה       | ערך
09/02/2022 12:16 | לחץ דם        | 163/92
09/02/2022 12:16 | דופק          | 59
09/02/2022 12:16 | משקל          | 72
09/02/2022 12:16 | סטורציה       | 99%
05/02/2022 09:47 | לחץ דם (בית)  | 143/64

דיון:
רקע (כמצוין בתקציר): ברקע: נפרופתיה סוכרתית שאובחנה לפני כ-5 שנים. בנוסף
chronic obstructive pulmonary disease, glaucoma, obstructive sleep apnea. היסטוריה:
ניתוח קיצור קיבה (שרוול) ב-2020, ירידה של כ-39 ק"ג; COVID-19 קל ב-2021. טיפול נוכחי: amlodipine
5 mg, atorvastatin 20 mg, ramipril 2.5 mg. ממצא קודם: p-ANCA שלילי/גבולי 1:20 ב-08/01/2022. 

ביקור מעקב. 

ירידה בתיאבון וקושי בשינה.

מהלך: הקריאטינין היה 2.43 בתחילת 2021, עלה ל-~3.0 בסביבות 24/12 (לאחר מנת פרינג'קט הראשונה
בסוף ינואר), ובהמשך ירד ל-~2.8 בינואר, וכעת עולה שוב ל-2.99 (eGFR (CKD-EPI) 20).

מעבדה אחרונה 06.02.2022: hgb:11.6 (11.6 בינואר, baseline ~12 לפני כן), יחס אלבומין/קריאטינין 501
mg/g (708 ב-ינואר); המוגלובין מסוכרר-7.7; GFR 20 (23 לפני כחודש, 22 בנובמבר, 22 באוקטובר); tsat
17; Ferritin 61 ng/mL.

Also: no hydronephrosis, no recent urine dipstick. TSH within normal limits. no iron deficiency.
זרחן תקין.

סרולוגיה: p-ANCA שלילי/גבולי 1:20 ב-08/01/2022, 1:20 ב-10/08/2021.
יחס חלבון/קריאטינין 0.8 mg/mg (06/02/2022)
— Page 2 of 3 —
<FF>המרכז הרפואי "גליל-ים" (סימולציה)
שם יחידה: מרפאה נפרולוגית
שם: משה כהן | ת.ז.: 000812250 (פיקטיבי) | גיל: 80 | מין: זכר
תאריך: 09/02/2022 שעה: 13:20 | מספר ביקור: 47795211
------------------------------------------------------------

לסיכום, ckd-iv-a3 על רקע נפרופתיה סוכרתית. ללא שינוי בטיפול ב-ace i.

המלצות:
** להתחיל ONE-ALPHA CAP 0.25 mcg - היפרפראתירואידיזם שניוני
** ייעוץ דיאטנית מומחית לאי ספיקת כליות
** מעבדה לפני הביקור הבא: TSAT, UACR, זרחן, ויטמין D, PTH, lipids
** ביקור חוזר בעוד 3 חודשים

נרשם ע"י: ד"ר נ. שגיא, מרפאה נפרולוגית
— Page 3 of 3 —
```
