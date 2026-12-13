# Missed lab mentions (test / template holdout)

Every miss on the test set. These are held-out lab names that are not in the lexicon, so nothing was extracted. Two examples per name.

**P009 · nephrology_visit · doc P009-D010 (2024-09-21)** · category `name: ?`

- text: `"דם => 11.8, קראטינין:2.36 (היה ב02/06/2024 2.34) ,GFR – 26 (28 באפריל 2024) ,Urea – 93; natr"`
- ground truth: egfr = 28 on 2024-04-22 (written as "באפריל 2024", month)
- extractor: NOT FOUND

---

**P010 · nephrology_visit · doc P010-D005 (2023-05-28)** · category `name: חומצת שתן`

- text: `"1C הוא 6.4\nגלוקוז בצום: 189\nLDL כולסטרול – 113\nחומצת שתן => 5.5\nכדוריות לבנוות = 8.8\nPLT הוא "`
- ground truth: uric_acid = 5.5 on 2023-05-08
- extractor: NOT FOUND

---

**P011 · nephrology_visit · doc P011-D021 (2025-10-19)** · category `name: ?`

- text: `"22, 1.66 ב07/05/2022), CKD-EPI eGFR – 25 (היה בNov 2023 30, 31 בדצמבר 2022, 34 ב 07/05/2022)"`
- ground truth: egfr = 31 on 2022-12-21 (written as "בדצמבר 2022", month)
- extractor: NOT FOUND

---

**P015 · nephrology_visit · doc P015-D005 (2023-08-07)** · category `name: PO4`

- text: `" (היה 1.16 בבדיקה הקודמת) ,Urea-52, Na – 137 ,K הוא 4.4, PO43.1, Ferr = 99, White cells: 5.1 "`
- ground truth: phosphorus = 3.1 on 2023-07-27
- extractor: NOT FOUND

---

**P016 · nephrology_visit · doc P016-D017 (2026-05-14)** · category `name: סטורציית טרנספרין`

- text: `"ט: 23\nאלבומין-3.4\nACR => 561\nldl chol: 41\nסטורציית טרנספרין 36\nכדוריות לבנות = 7.7\nטססיות – "`
- ground truth: tsat = 36 on 2026-04-27
- extractor: NOT FOUND

---

**P027 · nephrology_visit · doc P027-D005 (2021-01-19)** · category `name: ferritin`

- text: `"יחס אלבומין/קריאטינין:464 mg/g\nכולסטרול LDL = 129\nferritin: 343\nכדוריות לבנות 5.8\n\nלסיכום, מח"`
- ground truth: ferritin = 343 on 2021-01-12
- extractor: NOT FOUND

---

**P033 · nephrology_visit · doc P033-D012 (2025-04-22)** · category `name: אלבומין בסרום`

- text: `" מ\"ג/ד\"ל\nנתרן:136 mEq/L\nאשלגן => 4.3 mmol/L\nאלבומין בסרום – 3.9\nכדוריות לבנות הוא 7.8\n\nלסיכום"`
- ground truth: albumin = 3.9 on 2025-04-10
- extractor: NOT FOUND

---

**P037 · nephrology_visit · doc P037-D009 (2024-04-02)** · category `name: Haemoglobiin`

- text: `"rently: גרד בעור לסירוגין.\n\nמעבדה אחרונה 20/03: Haemoglobiin12.8, CREAT – 2.37 (היה ב-22.05.23"`
- ground truth: hemoglobin = 12.8 on 2024-03-20
- extractor: NOT FOUND

---

**P046 · nephrology_visit · doc P046-D007 (2023-12-07)** · category `name: פריטין`

- text: `" = 9.6\nפוספט-3.2\nHbA1c = 6.4 %\nגלוקוז בצום => 150\nפריטין => 58\nכדוריות לבנות: 7.8 K/µL\n\nלסיכ"`
- ground truth: ferritin = 58 on 2023-11-20
- extractor: NOT FOUND

---

**P047 · nephrology_visit · doc P047-D014 (2024-04-11)** · category `name: LDL-C`

- text: `"וא 25\nיחס אלבומין/קריאטינין-170 (219 ב27 במרץ 2022)\nLDL-C = 59\nכדוריות לבנות 6.1\n\nלסיכום, CK"`
- ground truth: ldl = 59 on 2024-04-03
- extractor: NOT FOUND

---

**P050 · ed_note · doc P050-D001 (2018-06-22)** · category `name: haemogglobin`

- text: `"לא פגיעה באיברים פנימיים, כליות תקינות.\nמעבדה: haemogglobin 12.4, Cr => 1.60\nהועבר/ה למחלקה או"`
- ground truth: hemoglobin = 12.4 on 2018-06-22
- extractor: NOT FOUND

---

**P060 · nephrology_visit · doc P060-D003 (2019-10-24)** · category `name: פריטין בסרום`

- text: `"ן:4.4 mmol/L\nאלבומין/קריאטינין בשתן הוא 65\nפריטין בסרום הוא 352\nכדוריות לבנות: 5.8\n\nלסיכום, C"`
- ground truth: ferritin = 352 on 2019-10-19
- extractor: NOT FOUND

---

**P065 · nephrology_visit · doc P065-D002 (2021-04-29)** · category `name: פריטין בסרום`

- text: `"ן בסרום = 4.2\nACR – 211 מ\"ג/גרם\nUA 5.9 mg/dL\nפריטין בסרום = 130\nכדוריות לבנות 5.6\nטסיות – 239"`
- ground truth: ferritin = 130 on 2021-04-26
- extractor: NOT FOUND

---

**P079 · nephrology_visit · doc P079-D008 (2024-03-16)** · category `name: רמת טקרולימוס`

- text: `"/ד\"ל\nK+:4.6\nביקרבונט 25 mmol/L\nCalcium 9.4\nרמת טקרולימוס => 5.5\nכדוריות לבנות = 8.8 K/µL\n\nלסי"`
- ground truth: tacrolimus = 5.5 on 2024-03-12
- extractor: NOT FOUND

---

**P081 · nephrology_visit · doc P081-D008 (2022-08-31)** · category `name: Albumin`

- text: `"=> 68 mg/dL\nNa+ 136\nאשלגן בסרום-4.7\nביקרבונט-26\nAlbumin הוא 4.0\nכדוריות לבנות 6.8\n\nלסיכום, ck"`
- ground truth: albumin = 4 on 2022-08-26
- extractor: NOT FOUND

---

**P085 · nephrology_visit · doc P085-D005 (2025-02-13)** · category `name: פרייטין בסרום`

- text: `" mmol/L\nפראטהורמון => 326\nכולסטרול LDL = 46\nפרייטין בסרום – 169\nכדוריות לבנות:7.7 K/µL\n\nלסיכו"`
- ground truth: ferritin = 169 on 2025-01-28
- extractor: NOT FOUND

---

**P086 · nephrology_visit · doc P086-D013 (2024-10-14)** · category `name: ckd-epi eggfr`

- text: `"6 (was 2.93 ב-2024-07-06, 3.01 ב מאי 2024), ckd-epi eggfr = 22 mL/min/1.73m2; Na הוא 142; K+"`
- ground truth: egfr = 22 on 2024-10-10
- extractor: NOT FOUND

---

**P088 · nephrology_visit · doc P088-D006 (2022-01-12)** · category `name: פריטין`

- text: `" g/L\nאלבומיין/קריאטינין בשתן = 72 מ\"ג/גרם\nLDL – 39\nפריטין – 45\nכדוריות לבנות:5.2 K/µL\n\nלסיכו"`
- ground truth: ferritin = 45 on 2021-12-29
- extractor: NOT FOUND

---

**P089 · nephrology_visit · doc P089-D006 (2025-03-27)** · category `name: Transferrin sat.`

- text: `"ולסטרול LDL – 119 mg/dL\nפריטין 46 ng/mL\nTransferrin sat. => 34\nכדוריות לבנות – 8.3\n\nלסיכום, "`
- ground truth: tsat = 34 on 2025-03-18
- extractor: NOT FOUND

---

**P092 · nephrology_visit · doc P092-D008 (2023-02-06)** · category `name: סטורציית טרנספרין`

- text: `"ול-88\nחומצה אורית => 3.2\nפריטין = 140\nסטורציית טרנספרין הוא 19\nכדוריות לבנות הוא 5.4\n\nלסיכום"`
- ground truth: tsat = 19 on 2023-02-03
- extractor: NOT FOUND

