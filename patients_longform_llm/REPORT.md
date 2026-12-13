# Long-form letters, Qwen-written prose: report

`patients_longform_llm/`: the same 40 patients and 285 nephrology letters as `patients_longform/` (same seed, same facts, tables, spans, copy-forward blocks and page layout). Qwen rewrote only the prose regions of each letter in one of 3 clinician styles (chosen per letter): the course narrative, the labs-with-comparisons paragraph, the extra-findings paragraph, the serology line. Every region is checked in code: same number tokens, every annotated span re-found by exact string search with the same count, '~' still attached to approximate values; repeated numeric values are accepted only if the whole sequence of numbers is unchanged. **A region that fails 3 attempts keeps its deterministic text** (no letter is dropped: that would break the copy-forward chain).

Letters per style: {'verbose': 99, 'codeswitch': 107, 'terse': 79}.

## Regions rewritten

| Region | Rewritten | Kept deterministic | Main reasons for keeping |
|---|---|---|---|
| course | 265 | 20 | garbled 9, count 8, ambiguous 2, script 1 |
| labs | 134 | 151 | ambiguous 92, numbers 19, count 15, script 15, garbled 8, unaligned 2 |
| findings | 169 | 116 | count 62, unchanged 30, numbers 11, garbled 9, length 3, script 1 |
| serology | 189 | 51 | garbled 25, ambiguous 15, script 8, unchanged 2, numbers 1 |

Total: 757 of 1095 regions rewritten (69%). Letters with at least one rewritten region: 278 / 285.

Annotation is unchanged by design (`validate.py --compare` checks that every labelled span of every document equals the deterministic set's), so label counts equal those of `patients_longform/`:

| Label | Spans |
|---|---|
| QUALITATIVE | 650 |
| NEGATED_FINDING | 764 |
| ORDERED_TEST | 1648 |
| TITER | 1003 |
| DOSE_EVENT | 286 |

## Before / after (deterministic vs Qwen)

### 1. P001 · P001-D010 · 2024-09-06 · region `course` · style `terse`

Before:

```
מהלך: הקראטינין היה 1.69 באפריל 2023, ואז נמדד ~1.7-1.8 ביוני–אוגוסט 2023, וכעת יציב ב-1.72 (GFR (CKD-EPI) 45).
```

After:

```
מהלך: קראטינין 1.69 — אפריל 2023. ~1.7-1.8 ביוני–אוגוסט 2023. כעת יציב, 1.72. GFR (CKD-EPI) 45.
```

### 2. P001 · P001-D006 · 2023-05-15 · region `course` · style `codeswitch`

Before:

```
מהלך: הcreatinine, וכעת 1.69 (GFR 47).
```

After:

```
מהלך: ה-baseline creatinine היה, נכון לעכשיו נמדד 1.69 עם GFR של 47.
```

### 3. P001 · P001-D001 · 2019-06-02 · region `findings` · style `verbose`

Before:

```
Also: ללא המטוריה; phosphorus normal, מגנזיום תקין 2.2, לא זוהה פיק מונוקלונלי.
```

After:

```
Also: לא נצפתה נוכחות של דם בשתן, ללא המטוריה; בנוסף, נמצא כי רמת הזרחן (phosphorus normal) נותרה בטווח התקין, ואף רמת המגנזיום (מגנזיום תקין 2.2) התייצב בערכו התקין, וכן בבדיקת האלקטרופורזה של החלבונים לא זוהה פיק מונוקלונלי.
```

### 4. P001 · P001-D013 · 2025-05-12 · region `course` · style `verbose`

Before:

```
מהלך: הקריאטינין היה 1.72 באוגוסט 2024, ואז נמדד ~1.8-1.9 בנובמבר–דצמבר 2024, וכעת יציב ב-1.75 (eGFR 44).
```

After:

```
מהלך: ערכי הקריאטינין שנבדקו הראו רמה של 1.72 באוגוסט 2024, ולאחר מכן נמצאו ערכים של ~1.8-1.9 בתקופת נובמבר–דצמבר 2024, וכיום המצביע על ייצוב של הערך ב-1.75, הדורש התייחסות גם לשיעור הסינון הכלייתי המשוער (eGFR) שעומד על 44.
```

### 5. P002 · P002-D013 · 2025-01-26 · region `serology` · style `codeswitch`

Before:

```
סרולוגיה: anti-dsDNA שלילי/גבולי 1:20 ב-18/02/2022, 1:20 בספטמבר 2021.
```

After:

```
סרולוגיה: anti-dsDNA עלה 1:20 ב-18/02/2022, בעוד 1:20 בספטמבר 2021 נחשב שלילי/גבולי.
```

## Unrelated (non-nephrology) letters

Written by Claude Sonnet sub agents (not Qwen) from a specialty + scenario + the patient's age and sex, placed 3-25 years before the end of the record. Same page layout as the nephrology letters; relevance `unrelated`; the case itself is unrelated (DIAGNOSIS spans with relevance `unrelated`, no ICD) but each letter carries 1-3 INCIDENTAL data points: numeric labs (LAB_VALUE, `incidental: true`, added to `ground_truth.labs` with `context: incidental`; creatinine is drawn from the patient's own baseline) or a qualitative result (QUALITATIVE, `incidental: true`, listed in `ground_truth.qualitative_findings`). No other lab, no kidney/urine words, no drug doses. Doc ids `P###-U###` are in `ground_truth.unrelated_documents`.

116 letters for 40 patients; by type {'clinic_note': 86, 'ed_note': 9, 'family_doctor_note': 10, 'discharge_letter': 11}.

By specialty: {'אנדוקרינולוגיה': 11, 'נוירולוגיה': 8, 'חדר מיון': 9, 'רופא משפחה': 10, 'קרדיולוגיה': 5, 'אורתופדיה': 5, 'שיניים': 6, 'עיניים': 12, 'עור': 10, 'גינקולוגיה': 5, 'כלי דם': 6, 'פסיכיאטריה': 12, 'כירורגיה': 6, 'אא"ג': 6, 'גסטרואנטרולוגיה': 5}.

Requests that failed all attempts (no letter added): 48.

Years before the end of the record (rounded to 5): {5: 39, 10: 21, 15: 28, 20: 13, 25: 15}.

### Example: P023-U001 · 2001-08-22 · גסטרואנטרולוגיה · clinic_note · 1 pages

```
המרכז הרפואי "גליל-ים" (סימולציה)
שם יחידה: מכון גסטרו
שם: פואד טל | ת.ז.: 000548415 (פיקטיבי) | גיל: 42 | מין: זכר
תאריך: 22/08/2001 שעה: 16:54 | מספר ביקור: 48857739
------------------------------------------------------------
סיכום ביקור במרפאה
אבחנות:
Colonic polyp
Screening colonoscopy

המטופל בן ארבעים ושתיים הופנה לקולונוסקופיית סקר לאור אח עם פוליפים במעי הגס. אין תלונות
עכשוויות. בבדיקות הקדם-פרוצדורליות: סידן 9.6, קריאטינין 1.33.

ההליך התבצע בסדציה עדינה, ללא קשיים טכניים. המכשיר הוחדר עד ה-cecum, ההכנה טובה. בקולון היורד
זוהה פוליפ פדונקולרי קטן שהוסר בלולאה ונאסף לבדיקה היסטולוגית. בשאר המעי לא נצפו ממצאים,
ובחלחולת נראו טחורים פנימיים קלים ללא דימום פעיל.

סיכום והמלצות: פוליפקטומיה מוצלחת. תשובת הפתולוגיה תישלח למרפאה. אכילה רגילה מהערב. בימים
הקרובים לשים לב לדימום מהרקטום, כאבי בטן או חום, ובמקרה כזה לפנות לחדר מיון. קביעת מועד
לקולונוסקופיית מעקב בהתאם לממצא ההיסטולוגי.

נרשם ע"י: ד"ר מ. אלון, מכון גסטרו
— Page 1 of 1 —
```

### Example: P021-U001 · 2001-12-16 · חדר מיון · ed_note · 1 pages

```
המרכז הרפואי "גליל-ים" (סימולציה)
שם יחידה: חדר מיון
שם: סלים נחום | ת.ז.: 000404645 (פיקטיבי) | גיל: 35 | מין: זכר
תאריך: 16/12/2001 שעה: 13:47 | מספר ביקור: 44548896
------------------------------------------------------------
סיכום ביקור במיון
אבחנות:
Ankle sprain
No fracture on X-ray

סיבת פנייה: חבלה בקרסל ימין תוך כדי משחק כדורגל, כאב ונפיחות, מתקשה להעמיד משקל מלא.

רקע: בריא, ללא מחלות רקע וללא תרופות קבועות. אין רגישות ידועה לתרופות.

בבדיקה: נפיחות ושטף דם מעל הקרסל הצידי, רגישות מעל ה-ATFL. אין רגישות בעצם בקצה המלאולוס ובבסיס
המטטרסל החמישי. המפרק יציב, נוירווסקולרי דיסטלי תקין. במסגרת בדיקות הדם בקבלה: PLT 320.

צילום קרסל בהקרנות AP, לטרלי ו-mortise: ללא שבר וללא נקע, ה-mortise סימטרי.

אבחנה: Sprain של הקרסל.

המלצות: RICE, חבישה אלסטית או סד אחורי לימים הראשונים, הליכה בעזרת קביים לפי הצורך, משכך כאב
ממשפחת ה-NSAIDs עם אוכל בעת הצורך. המשך מעקב אצל רופא המשפחה בעוד שבוע עד שבועיים והפניה
לפיזיותרפיה. פנייה חוזרת למיון בהחמרת כאב, חוסר יכולת לדרוך או חוסר תחושה.

נרשם ע"י: ד"ר נ. שגיא, חדר מיון
— Page 1 of 1 —
```
