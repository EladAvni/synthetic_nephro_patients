# Walkthrough: P001 (dev)

Ground truth: מצב לאחר השתלת כליה, CKD 3b at last visit. 16 documents. Extractor saw text only.

## Labs per document, source offsets, resolved date

| Doc | Type | Test | Value (canonical) | Written | Date used | How date was resolved | Hist | GT match |
|---|---|---|---|---|---|---|---|---|
| P001-D003 | nephrology_visit | hemoglobin | 12.20 | 12.2 | 2021-11-02 | day (day) |  | yes |
| P001-D003 | nephrology_visit | creatinine | 1.25 | 1.25 | 2021-11-02 | day (day) |  | yes |
| P001-D003 | nephrology_visit | egfr | 44.00 | 44 | 2021-11-02 | day (day) |  | yes |
| P001-D003 | nephrology_visit | urea | 56.86 | 20.3 | 2021-11-02 | day (day) |  | yes |
| P001-D003 | nephrology_visit | sodium | 144.00 | 144 | 2021-11-02 | day (day) |  | yes |
| P001-D003 | nephrology_visit | potassium | 4.00 | 4.0 | 2021-11-02 | day (day) |  | yes |
| P001-D003 | nephrology_visit | bicarbonate | 26.00 | 26 | 2021-11-02 | day (day) |  | yes |
| P001-D003 | nephrology_visit | calcium | 9.42 | 2.35 | 2021-11-02 | day (day) |  | yes |
| P001-D003 | nephrology_visit | phosphorus | 3.30 | 3.3 | 2021-11-02 | day (day) |  | yes |
| P001-D003 | nephrology_visit | pth | 109.00 | 109 | 2021-11-02 | day (day) |  | yes |
| P001-D003 | nephrology_visit | uacr | 102.00 | 102 | 2021-11-02 | day (day) |  | yes |
| P001-D003 | nephrology_visit | uric_acid | 5.90 | 5.9 | 2021-11-02 | day (day) |  | yes |
| P001-D003 | nephrology_visit | tsat | 17.00 | 17. | 2021-11-02 | day (day) |  | yes |
| P001-D005 | nephrology_visit | hemoglobin | 12.00 | 12.0 | 2022-05-05 | day (day_no_year) |  | yes |
| P001-D005 | nephrology_visit | hemoglobin | 12.20 | 12.2 | 2021-11-02 | day (day) | yes | yes |
| P001-D005 | nephrology_visit | creatinine | 1.30 | 1.30 | 2022-05-05 | day (day_no_year) |  | yes |
| P001-D005 | nephrology_visit | creatinine | 1.25 | 1.25 | 2021-11-02 | day (month) | yes | yes |
| P001-D005 | nephrology_visit | urea | 52.00 | 52 | 2022-05-05 | day (day_no_year) |  | yes |
| P001-D005 | nephrology_visit | sodium | 140.00 | 140 | 2022-05-05 | day (day_no_year) |  | yes |
| P001-D005 | nephrology_visit | potassium | 4.00 | 4.0 | 2022-05-05 | day (day_no_year) |  | yes |
| P001-D005 | nephrology_visit | ldl | 90.00 | 90 | 2022-05-05 | day (day_no_year) |  | yes |
| P001-D005 | nephrology_visit | uric_acid | 5.90 | 5.9 | 2022-05-05 | day (day_no_year) |  | yes |
| P001-D005 | nephrology_visit | tacrolimus | 5.40 | 5.4 | 2022-05-05 | day (day_no_year) |  | yes |
| P001-D008 | nephrology_visit | hemoglobin | 11.80 | 11.8 | 2022-08-13 | day (month) |  | yes |
| P001-D008 | nephrology_visit | creatinine | 1.25 | 1.25 | 2022-08-13 | day (month) |  | yes |
| P001-D008 | nephrology_visit | creatinine | 1.30 | 1.30 | 2022-05-05 | day (month_no_year) | yes | yes |
| P001-D008 | nephrology_visit | creatinine | 1.25 | 1.25 | 2021-11-02 | day (month) | yes | yes |
| P001-D008 | nephrology_visit | egfr | 44.00 | 44 | 2022-08-13 | day (month) |  | yes |
| P001-D008 | nephrology_visit | sodium | 140.00 | 140 | 2022-08-13 | day (month) |  | yes |
| P001-D008 | nephrology_visit | potassium | 4.30 | 4.3 | 2022-08-13 | day (month) |  | yes |
| P001-D008 | nephrology_visit | bicarbonate | 25.00 | 25 | 2022-08-13 | day (month) |  | yes |
| P001-D008 | nephrology_visit | calcium | 9.60 | 9.6 | 2022-08-13 | day (month) |  | yes |
| P001-D008 | nephrology_visit | phosphorus | 3.70 | 3.7 | 2022-08-13 | day (month) |  | yes |
| P001-D008 | nephrology_visit | albumin | 3.70 | 3.7 | 2022-08-13 | day (month) |  | yes |
| P001-D008 | nephrology_visit | ldl | 86.00 | 86 | 2022-08-13 | day (month) |  | yes |
| P001-D008 | nephrology_visit | uric_acid | 6.10 | 6.1 | 2022-08-13 | day (month) |  | yes |
| P001-D008 | nephrology_visit | ferritin | 55.00 | 55 | 2022-08-13 | day (month) |  | yes |
| P001-D010 | nephrology_visit | hemoglobin | 12.00 | 12.0 | 2023-12-23 | day (month_no_year) |  | yes |
| P001-D010 | nephrology_visit | creatinine | 1.38 | 1.38 | 2023-12-23 | day (month_no_year) |  | yes |
| P001-D010 | nephrology_visit | creatinine | 1.25 | 1.25 | 2022-08-13 | day (month) | yes | yes |
| P001-D010 | nephrology_visit | creatinine | 1.30 | 1.30 | 2022-05-05 | day (day) | yes | yes |
| P001-D010 | nephrology_visit | creatinine | 1.25 | 1.25 | 2021-11-02 | day (month) | yes | yes |
| P001-D010 | nephrology_visit | egfr | 39.00 | 39 | 2023-12-23 | day (month_no_year) |  | yes |
| P001-D010 | nephrology_visit | urea | 59.00 | 59 | 2023-12-23 | day (month_no_year) |  | yes |
| P001-D010 | nephrology_visit | sodium | 141.00 | 141 | 2023-12-23 | day (month_no_year) |  | yes |
| P001-D010 | nephrology_visit | potassium | 4.50 | 4.5 | 2023-12-23 | day (month_no_year) |  | yes |
| P001-D010 | nephrology_visit | potassium | 4.30 | 4.3 | 2022-08-13 | day (month) | yes | yes |
| P001-D010 | nephrology_visit | potassium | 4.00 | 4.0 | 2022-05-05 | day (day) | yes | yes |
| P001-D010 | nephrology_visit | pth | 139.62 | 14.8 | 2023-12-23 | day (month_no_year) |  | yes |
| P001-D010 | nephrology_visit | uacr | 70.00 | 70 | 2023-12-23 | day (month_no_year) |  | yes |
| P001-D010 | nephrology_visit | ferritin | 52.00 | 52 | 2023-12-23 | day (month_no_year) |  | yes |
| P001-D010 | nephrology_visit | tsat | 38.00 | 38 | 2023-12-23 | day (month_no_year) |  | yes |
| P001-D010 | nephrology_visit | tacrolimus | 6.60 | 6.6 | 2023-12-23 | day (month_no_year) |  | yes |
| P001-D014 | nephrology_visit | hemoglobin | 12.00 | 12.0 | 2024-11-12 | day (day) |  | yes |
| P001-D014 | nephrology_visit | hemoglobin | 12.00 | 12.0 | 2023-12-23 | day (day) | yes | yes |
| P001-D014 | nephrology_visit | creatinine | 1.34 | 1.34 | 2024-11-12 | day (day) |  | yes |
| P001-D014 | nephrology_visit | creatinine | 1.38 | 1.38 | 2023-12-23 | day (month) | yes | yes |
| P001-D014 | nephrology_visit | egfr | 40.00 | 40 | 2024-11-12 | day (day) |  | yes |
| P001-D014 | nephrology_visit | urea | 46.00 | 46 | 2024-11-12 | day (day) |  | yes |
| P001-D014 | nephrology_visit | sodium | 141.00 | 141 | 2024-11-12 | day (day) |  | yes |
| P001-D014 | nephrology_visit | potassium | 4.60 | 4.6 | 2024-11-12 | day (day) |  | yes |
| P001-D014 | nephrology_visit | uacr | 77.00 | 77 | 2024-11-12 | day (day) |  | yes |
| P001-D014 | nephrology_visit | uric_acid | 6.60 | 6.6 | 2024-11-12 | day (day) |  | yes |
| P001-D014 | nephrology_visit | ferritin | 64.00 | 64 | 2024-11-12 | day (day) |  | yes |
| P001-D014 | nephrology_visit | tsat | 23.00 | 23 | 2024-11-12 | day (day) |  | yes |
| P001-D014 | nephrology_visit | tacrolimus | 7.30 | 7.3 | 2024-11-12 | day (day) |  | yes |
| P001-D014 | nephrology_visit | platelets | 169.00 | 169. | 2024-11-12 | day (day) |  | yes |
| P001-D016 | nephrology_visit | hemoglobin | 11.40 | 11.4 | 2026-09-05 | day (month) |  | yes |
| P001-D016 | nephrology_visit | creatinine | 1.48 | 1.48 | 2026-09-05 | day (month) |  | yes |
| P001-D016 | nephrology_visit | creatinine | 1.34 | 1.34 | 2024-11-12 | day (month) | yes | yes |
| P001-D016 | nephrology_visit | creatinine | 1.38 | 1.38 | 2023-12-23 | day (month) | yes | yes |
| P001-D016 | nephrology_visit | egfr | 35.00 | 35 | 2026-09-05 | day (month) |  | yes |
| P001-D016 | nephrology_visit | urea | 56.00 | 56 | 2026-09-05 | day (month) |  | yes |
| P001-D016 | nephrology_visit | potassium | 4.50 | 4.5 | 2026-09-05 | day (month) |  | yes |
| P001-D016 | nephrology_visit | potassium | 4.60 | 4.6 | 2024-11-12 | day (month) | yes | yes |
| P001-D016 | nephrology_visit | potassium | 4.50 | 4.5 | 2023-12-23 | day (month) | yes | yes |
| P001-D016 | nephrology_visit | potassium | 4.30 | 4.3 | 2022-08-13 | day (month) | yes | yes |
| P001-D016 | nephrology_visit | calcium | 9.40 | 9.4 | 2026-09-05 | day (month) |  | yes |
| P001-D016 | nephrology_visit | albumin | 3.80 | 38 | 2026-09-05 | day (month) |  | yes |
| P001-D016 | nephrology_visit | pth | 167.00 | 167 | 2026-09-05 | day (month) |  | yes |

(first 80 narrative mentions shown; lab-report tables parse trivially and are all correct on dev)

## Medications: extractor vs ground truth

| Drug | Active at end: pred / GT | Start pred (window, source) | Start GT | Stop pred (window, source) | Stop GT |
|---|---|---|---|---|---|
| allopurinol | true / true | - | 2014-07-12 (baseline) | - | - |
| amlodipine | true / true | - | 2018-11-13 (baseline) | - | - |
| metformin | true / true | - | 2013-12-07 (baseline) | - | - |
| mmf | true / true | - | 2018-11-13 (baseline) | - | - |
| prednisone | true / true | - | 2018-11-13 (baseline) | - | - |
| tacrolimus | true / true | - | 2018-11-13 (baseline) | - | - |
| etoricoxib | false / false | 2024-04-21 [2024-04-21..2024-05-05] rx | 2024-04-26 (post-op pain) | 2024-04-28 [2024-04-21..2024-12-03] course_end | 2024-06-14 (stopped) |

## Events

| Type | Extracted date (precision) | Relevance | GT date | GT relevance |
|---|---|---|---|---|
| cholecystectomy | 2003 (year) | unrelated | 2003-12-09 | unrelated |
| hernia | 2017-03-23 (day) | unrelated | 2017-03-23 | unrelated |
| hip_fracture | 2021-10-07 (day) | unrelated | 2021-10-07 | unrelated |
| knee | 2024-04-21 (day) | unrelated | 2024-04-21 | unrelated |

## Diagnoses (ICD) found / GT

- V42.0 KIDNEY TRANSPLANT STATUS (renal): found
- 250.00 DIABETES MELLITUS TYPE 2 (related): found
- 274.9 GOUT (related): found
- 389.9 HEARING LOSS (unrelated): found
- 401.9 ESSENTIAL HYPERTENSION (related): found

## CKD stage

extracted {"stage":"3b","alb":"A2"} vs GT 3b
