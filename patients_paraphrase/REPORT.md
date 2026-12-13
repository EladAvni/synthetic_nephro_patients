# Paraphrase test set: report

One-shot, independent test set. 30 patients, generated with a NEW seed (909, `--variety`, no holdout aliases), free text rewritten by `mlx-community/Qwen4-35B-A3B-6bit-text` in 3 clinician styles. **Not to be used for tuning; do not run the extractor on it until the final check.**

## Documents kept / dropped

A document is *rewritten* if it has a free-text region and every check passed, *dropped* if any region failed all 3 attempts, and *no free text* (lab reports, imaging) if there was nothing to rewrite. Dropped documents are removed from that style's patient.json (ground truth is unchanged); no-free-text documents are kept verbatim.

| Style | Rewritten | No free text (kept verbatim) | Dropped | Rewritten share of attempted |
|---|---|---|---|---|
| codeswitch | 286 | 272 | 3 | 99.0% |
| terse | 280 | 272 | 9 | 96.9% |
| verbose | 278 | 272 | 11 | 96.2% |

Model calls: 991 (up to 3 attempts per region). Rejected attempts by first failing check: numbers 64, count 54, ambiguous 27, length 2.

Final drop reasons (documents): numbers 9, ambiguous 9, count 5.

By document type (all styles):

| Type | Rewritten | Dropped |
|---|---|---|
| clinic_note | 79 | 8 |
| discharge_letter | 114 | 3 |
| ed_note | 6 | 0 |
| family_doctor_note | 48 | 6 |
| nephrology_visit | 597 | 6 |

## Checks, in code

- every number token of the rewritten region is the same multiset as before (dates, doses, values);
- every ground-truth span in the region is re-located by exact string search (numbers must not be glued to other digits). A span text that was unique must still occur exactly once; a text that occurred n times must occur n times, and spans sharing a text must carry identical annotations (otherwise a reordering could swap them), else the document is dropped;
- after assembly `new_text[start:end] == span.text` for every span of the document;
- never touched: lab-report tables, imaging reports, headers, diagnosis/medication tables, the visit's lab paragraph, the summary line and recommendations.

Layout: `original/` (the same 30 patients, untouched control), `terse/`, `verbose/`, `codeswitch/` (each `P###/patient.json` + `documents/*.txt`), `paraphrase_log.jsonl` (one line per document and style).

## Five before / after examples

### 1. P001 · P001-D004 · nephrology_visit · style `terse`

Before:

```
שאובחנה לפני כ-1 שנים. בנוסף atrial fibrillation, depression, essential hypertension. עבר: קולונוסקופיה ב-2007 עם כריתת פוליפים; ניתוח קטרקט עין ימין ב-2019; כריתת BCC מהאף ב-2022; COVID-19 קל ב-2022. 

הופנה/תה למעקב נפרולוגי לאור אלבומינוריה.

Currently
```

After:

```
— אובחנה ~1 שנים קודם. נוסף: atrial fibrillation, depression, essential hypertension. עבר רפואי: קולונוסקופיה ב-2007 עם כריתת פוליפים; ניתוח קטרקט עין ימין ב-2019; כריתת BCC מהאף ב-2022; אשפוז עקב COVID-19 קל ב-2022.

הפניה למעקב נפרולוגי בשל אלבומינוריה.

נוכחי
```

### 2. P001 · P001-D007 · nephrology_visit · style `verbose`

Before:

```
: נפרופתיה מסוג IgA (אובחנה בביופסיה) שאובחנה לפני כ-1 שנים. בנוסף osteoporosis, gout, depression. 

ביקור מעקב. ברקע מאז הביקור הקודם: תיקון בקע מפשעתי. 

כעת קוצר נשימה במאמץ בינוני, ללא כאבים ב
```

After:

```
רפואי: מטופלת זו אובחנה כחולת מחלת נפרופתיה מסוג IgA (אובחנה בביופסיה), אשר אובחנה לראשונה לפני כ-1 שנים. כמו כן, סובלת additionally מ- osteoporosis, מ- gout, ומ- depression.

המטופלת מגיעה לביקור מעקב שגרתי. ברקע מאז הביקור הקודם: תיקון בקע מפשעתי, שבוצע בהצלחה.

כיום מדווחת המטופלת על הופעה של קוצר נשימה במאמץ גופני בדרגה בינונית, ואין לה כל כאב באזור ה
```

### 3. P001 · P001-D009 · nephrology_visit · style `codeswitch`

Before:

```
כולל נפרופתיה מסוג IgA (אובחנה בביופסיה) שאובחנה לפני כ-1 שנים. בנוסף gout, essential hypertension, depression. עבר: קולונוסקופיה ב-2007 עם כריתת פוליפים. 

ביקור מעקב.
```

After:

```
: נפרופתיה מסוג IgA (אובחנה בביופסיה) אובחנה לפני כ-1 שנים. additionally pt נושא gout, essential hypertension, depression. past history: בוצעה קולונוסקופיה ב-2007 עם כריתת פוליפים.

follow-up visit.

מציג
```

### 4. P004 · P004-D001 · discharge_letter · style `verbose`

Before:

```
החלפת מפרק ברך שמאל (TKR). מהלך תקין. פיזיותרפיה.
מעבדה לאחר ניתוח: המוגלובין 11.0, קריאטינין בסרום:1.25
טיפול: ARCOXIA TAB 90 mg
```

After:

```
ביצוע החלפה מלאה של מפרק הברך השמאלי (TKR), התברר כי מהלך ההחלמה התנהל באופן תקין ורגיל, ובמסגרת הטיפול שניתן התבצעה גם פיזיותרפיה. בבדיקות המעבדה שנערכו לאחר הניתוח נמצא כי המוגלובין עמד על 11.0, ואילו קריאטינין בסרום:1.25
הטיפול הפarmacולוגי שכלל את התרופה ARCOXIA TAB 90 mg המשיך כמוביל.
```

### 5. P001 · P001-D001 · clinic_note · style `codeswitch`

Before:

```
לאחר ניתוח פאקו + IOL עין ימין. חדות ראיה 6/9. לחץ תוך עיני תקין
```

After:

```
-pt עבר ניתוח פאקו + IOL בעין ימין. VA עומדת על 6/9. IOP נמצא in normal range
```
