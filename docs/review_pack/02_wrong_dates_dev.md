# Wrong dates (dev)

Value and test were right, the date was not. Category = main/historical and the date phrase type. Most are month-only phrases where no lab report in the record has that draw, so the extractor reports the month only (precision `month`) and a month-level answer counts as correct if the month matches.

**P011 · discharge_letter · doc P011-D007 (2024-02-10)** · category `main / discharge_letter`

- text: `"כללי ירוד, ל\"ד נמוך שהגיב לנוזלים. במעבדה בקבלה: Creatinine 189 µmol/L, K+-5.2 mmol/L, WBC12."`
- ground truth: creatinine = 2.14 on 2024-02-10
- extractor: creatinine = 2.14 on 2024-02-14 (precision: day)

---

**P022 · nephrology_visit · doc P022-D019 (2026-05-15)** · category `main / nephrology_visit`

- text: `"VID-19. \n\nמתאר/ת השתנה מרובה בלילה.\n\nבדיקות מ-Apr 2026: Hb.-12.2; S-Creat: 2.24 (קודם 2.37 ב 2"`
- ground truth: hemoglobin = 12.2 on 2026-04-26
- extractor: hemoglobin = 12.20 on 2026-04-30 (precision: day)

---

**P022 · nephrology_visit · doc P022-D019 (2026-05-15)** · category `main / nephrology_visit`

- text: `"ת השתנה מרובה בלילה.\n\nבדיקות מ-Apr 2026: Hb.-12.2; S-Creat: 2.24 (קודם 2.37 ב 28/02, ב Oct 202"`
- ground truth: creatinine = 2.24 on 2026-04-26
- extractor: creatinine = 2.24 on 2026-04-30 (precision: day)

---

**P023 · nephrology_visit · doc P023-D011 (2026-04-16)** · category `hist / approx`

- text: `"ינין:1.72 (was 2.81 בFeb 2026, בפברואר 3.41, לפני כחצי שנה: 1.57); gfr 40, אוריאה בדם 73 ,אשלג"`
- ground truth: creatinine = 1.57 on 2025-10-31 (written as "לפני כחצי שנה", approx)
- extractor: creatinine = 1.57 on 2025-09-05 (precision: day)

---

**P032 · nephrology_visit · doc P032-D018 (2025-02-22)** · category `hist / month`

- text: `"מ-01/02:\nהמוגלובין בדם 12.1 גר'/ד\"ל (היה 12.1 ב-ינואר 2025, 11.9 באוקטובר 2024)\nקריאטינין בסרו"`
- ground truth: hemoglobin = 11.9 on 2024-10-26 (written as "באוקטובר 2024", month)
- extractor: hemoglobin = 11.90 on 2024-10-06 (precision: day)

---

**P038 · nephrology_visit · doc P038-D026 (2026-06-18)** · category `hist / month_no_year`

- text: `"6/01); eGFR: 46 mL/min/1.73m2, נתרן 136; אשלגן 4.2 (ב-ינואר 4.3, 4.3 לפני כחצי שנה), ביקרבונט"`
- ground truth: potassium = 4.3 on 2026-01-09 (written as "ב-ינואר", month_no_year)
- extractor: potassium = 4.30 on 2026-01-06 (precision: day)

---

**P038 · nephrology_visit · doc P038-D026 (2026-06-18)** · category `hist / approx`

- text: `"; eGFR: 46 mL/min/1.73m2, נתרן 136; אשלגן 4.2 (ב-ינואר 4.3, 4.3 לפני כחצי שנה), ביקרבונט: 26 "`
- ground truth: potassium = 4.3 on 2026-01-06 (written as "לפני כחצי שנה", approx)
- extractor: potassium = 4.30 on 2026-01-09 (precision: day)

---

**P043 · nephrology_visit · doc P043-D017 (2025-08-16)** · category `hist / month`

- text: `"סירוגין.\n\nמעבדה אחרונה יולי: המוגלובין:11.1 (was ב Jul 2025 11.3, ב-24/05/2025 היה 11.3), crea"`
- ground truth: hemoglobin = 11.3 on 2025-07-06 (written as "ב Jul 2025", month)
- extractor: hemoglobin = 11.30 on 2025-07-30 (precision: day)

---

**P081 · discharge_letter · doc P081-D007 (2025-08-23)** · category `main / discharge_letter`

- text: `"ה עם סימני התייבשות. במעבדה בקבלה: קריאטינין:244 µmol/L, k+ 4.8 mmol/L, WBC 15.6, CRP 108.2 m"`
- ground truth: potassium = 4.8 on 2025-08-23
- extractor: potassium = 4.80 on 2025-08-27 (precision: day)

---

**P200 · nephrology_visit · doc P200-D026 (2026-11-29)** · category `hist / relative_prev`

- text: `"026:\nהמוגלובין-12.3\nקריאטינין 2.47 mg/dL (בבדיקה הקודמת היה 2.36, ב20/07/2026: 2.43)\nGFR:25 mL"`
- ground truth: creatinine = 2.36 on 2026-07-09 (written as "בבדיקה הקודמת", relative_prev)
- extractor: creatinine = 2.36 on 2026-07-20 (precision: day)

