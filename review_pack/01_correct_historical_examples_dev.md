# Correct resolutions of historical values (dev)

Cases where the "(was X on <date>)" text was parsed, the date resolved, and everything matched ground truth. One or two per date-phrase type.

**P001 · nephrology_visit · doc P001-D005 (2022-05-08)** · category `day`

- text: `" בתיאבון וקושי בשינה.\n\nLabs 05/05: המוגלובין-12.0 g/dL (היה 12.2 ב-02/11/2021), קריאטינין: 1.3"`
- ground truth: hemoglobin = 12.2 on 2021-11-02 (written as "ב-02/11/2021", day)
- extractor: hemoglobin = 12.20 on 2021-11-02 (precision: day)

---

**P001 · nephrology_visit · doc P001-D005 (2022-05-08)** · category `month`

- text: `"יה 12.2 ב-02/11/2021), קריאטינין: 1.30 mg/dL (ב נובמבר 2021 1.25) ,אוריה בדם-52, na: 140 mmol/"`
- ground truth: creatinine = 1.25 on 2021-11-02 (written as "ב נובמבר 2021", month)
- extractor: creatinine = 1.25 on 2021-11-02 (precision: day)

---

**P002 · nephrology_visit · doc P002-D006 (2024-11-18)** · category `month_no_year`

- text: `"מעבדה אחרונה 29/10/2024: המוגלובין בדם 12.4, קראטינין 2.03 (2.02 ב יולי); ura (serum):67; נתרן"`
- ground truth: creatinine = 2.02 on 2024-07-17 (written as "ב יולי", month_no_year)
- extractor: creatinine = 2.02 on 2024-07-17 (precision: day)

---

**P002 · nephrology_visit · doc P002-D009 (2025-03-24)** · category `month`

- text: `"mplaints.\n\nמעבדה אחרונה 04/03/2025:\nהמוגלובין בדם:12.2 (היה 11.3 ב-Jan 2025, 10.7 ב11/01)\nקריא"`
- ground truth: hemoglobin = 11.3 on 2025-01-16 (written as "ב-Jan 2025", month)
- extractor: hemoglobin = 11.30 on 2025-01 (precision: month)

---

**P003 · nephrology_visit · doc P003-D006 (2022-07-31)** · category `day`

- text: `"022: Hb.:12.3 g/dL; Creatinine 2.27 mg/dL (קודם ב09/04/2021 2.10), GFR27, UREA:95 mg/dL; K 4.9"`
- ground truth: creatinine = 2.1 on 2021-04-09 (written as "ב09/04/2021", day)
- extractor: creatinine = 2.10 on 2021-04-09 (precision: day)

---

**P003 · nephrology_visit · doc P003-D008 (2022-11-21)** · category `relative_prev`

- text: `"במבר 2022: hemoglobin 12.2; Creatinine-2.29 (בבדיקה הקודמת: 2.27, ב Apr 2021 2.10), eGFR (CKD-"`
- ground truth: creatinine = 2.27 on 2022-07-25 (written as "בבדיקה הקודמת", relative_prev)
- extractor: creatinine = 2.27 on 2022-07-25 (precision: day)

---

**P004 · nephrology_visit · doc P004-D006 (2021-03-31)** · category `relative_prev`

- text: `"o complaints.\n\nבדיקות מ-מרץ 2021: HGB-13.1, Cr: 2.17 mg/dL (2.10 בבדיקה הקודמת), GFR (CKD-EPI)"`
- ground truth: creatinine = 2.1 on 2020-03-04 (written as "בבדיקה הקודמת", relative_prev)
- extractor: creatinine = 2.10 on 2020-03-04 (precision: day)

---

**P004 · nephrology_visit · doc P004-D008 (2022-02-18)** · category `day_no_year`

- text: `":12.5 g/dL (היה ב-May 2021: 12.7), Cr-2.33 (was ב-20/05 היה 2.21, ב-מרץ 2021 2.17), GFR31 ,Na "`
- ground truth: creatinine = 2.21 on 2021-05-20 (written as "ב-20/05", day_no_year)
- extractor: creatinine = 2.21 on 2021-05-20 (precision: day)

---

**P005 · nephrology_visit · doc P005-D012 (2025-04-21)** · category `month_no_year`

- text: `"ת מ-Apr 2025:\nהמוגלובין בדם 11.7\nCr 210 µmol/L (היה ב דצמבר 2.23, 1.91 באפריל 2023)\neGFR (CKD-"`
- ground truth: creatinine = 2.23 on 2024-12-19 (written as "ב דצמבר", month_no_year)
- extractor: creatinine = 2.23 on 2024-12-19 (precision: day)

---

**P005 · nephrology_visit · doc P005-D018 (2025-12-29)** · category `day_no_year`

- text: `"דיקות מ-26.12.25: המוגלוין: 11.3; CREAT 2.35 (קודם ב-26/08: 2.34, 2.39 ב02/07); GFR (CKD-EPI)-"`
- ground truth: creatinine = 2.34 on 2025-08-26 (written as "ב-26/08", day_no_year)
- extractor: creatinine = 2.34 on 2025-08-26 (precision: day)

---

**P008 · nephrology_visit · doc P008-D023 (2026-11-05)** · category `approx`

- text: `"דם 12.3 ,קראטינין:1.32 (קודם בבדיקה הקודמת 1.23, לפני כשנה: 1.29, ב30/09/2025 היה 1.27), GFR-4"`
- ground truth: creatinine = 1.29 on 2025-11-12 (written as "לפני כשנה", approx)
- extractor: creatinine = 1.29 on 2025-11-12 (precision: day)

---

**P009 · nephrology_visit · doc P009-D009 (2025-11-09)** · category `approx`

- text: `"025: HGB12.9, crat-1.71 (במאי 2025 1.67, 1.63 בנובמבר 2024, 1.58 לפני כשנה) ,eGFR 43 (לפני כחצ"`
- ground truth: creatinine = 1.58 on 2024-10-07 (written as "לפני כשנה", approx)
- extractor: creatinine = 1.58 on 2024-09-25..2024-12-24 (precision: window)

