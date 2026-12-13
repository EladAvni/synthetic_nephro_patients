# Walkthrough: P002 (dev)

Ground truth: נפרופתיה סוכרתית, CKD 4 at last visit. 18 documents. Extractor saw text only.

## Labs per document, source offsets, resolved date

| Doc | Type | Test | Value (canonical) | Written | Date used | How date was resolved | Hist | GT match |
|---|---|---|---|---|---|---|---|---|
| P002-D004 | nephrology_visit | hemoglobin | 12.50 | 12.5 | 2024-07-17 | day (month) |  | yes |
| P002-D004 | nephrology_visit | creatinine | 2.02 | 2.02 | 2024-07-17 | day (month) |  | yes |
| P002-D004 | nephrology_visit | egfr | 36.00 | 36 | 2024-07-17 | day (month) |  | yes |
| P002-D004 | nephrology_visit | potassium | 4.80 | 4.8 | 2024-07-17 | day (month) |  | yes |
| P002-D004 | nephrology_visit | bicarbonate | 24.00 | 24 | 2024-07-17 | day (month) |  | yes |
| P002-D004 | nephrology_visit | albumin | 3.90 | 3.9 | 2024-07-17 | day (month) |  | yes |
| P002-D004 | nephrology_visit | glucose | 159.00 | 159 | 2024-07-17 | day (month) |  | yes |
| P002-D004 | nephrology_visit | uric_acid | 5.70 | 5.7 | 2024-07-17 | day (month) |  | yes |
| P002-D004 | nephrology_visit | ferritin | 177.00 | 177. | 2024-07-17 | day (month) |  | yes |
| P002-D006 | nephrology_visit | hemoglobin | 12.40 | 12.4 | 2024-10-29 | day (day) |  | yes |
| P002-D006 | nephrology_visit | creatinine | 2.03 | 2.03 | 2024-10-29 | day (day) |  | yes |
| P002-D006 | nephrology_visit | creatinine | 2.02 | 2.02 | 2024-07-17 | day (month_no_year) | yes | yes |
| P002-D006 | nephrology_visit | sodium | 136.00 | 136 | 2024-10-29 | day (day) |  | yes |
| P002-D006 | nephrology_visit | potassium | 4.70 | 4.7 | 2024-10-29 | day (day) |  | yes |
| P002-D006 | nephrology_visit | bicarbonate | 26.00 | 26 | 2024-10-29 | day (day) |  | yes |
| P002-D006 | nephrology_visit | calcium | 9.02 | 2.25 | 2024-10-29 | day (day) |  | yes |
| P002-D006 | nephrology_visit | phosphorus | 3.10 | 3.1 | 2024-10-29 | day (day) |  | yes |
| P002-D006 | nephrology_visit | hba1c | 8.00 | 8.0 | 2024-10-29 | day (day) |  | yes |
| P002-D006 | nephrology_visit | ldl | 40.00 | 40 | 2024-10-29 | day (day) |  | yes |
| P002-D006 | nephrology_visit | platelets | 182.00 | 182. | 2024-10-29 | day (day) |  | yes |
| P002-D006 | nephrology_visit | ?ura | 67.00 | 67 | 2024-10-29 | day (day) |  | **NO** |
| P002-D008 | discharge_letter | creatinine | 3.73 | 3.73 | 2025-01-03..2025-01-17 | window (doc) |  | yes |
| P002-D008 | discharge_letter | potassium | 5.30 | 5.3 | 2025-01-03..2025-01-17 | window (doc) |  | yes |
| P002-D008 | discharge_letter | wbc | 13.10 | 13.1 | 2025-01-03..2025-01-17 | window (doc) |  | yes |
| P002-D008 | discharge_letter | crp | 96.30 | 96.3 | 2025-01-03..2025-01-17 | window (doc) |  | yes |
| P002-D008 | discharge_letter | creatinine | 3.33 | 3.33 | 2025-01-13..2025-01-20 | window (doc) |  | yes |
| P002-D009 | nephrology_visit | hemoglobin | 12.20 | 12.2 | 2025-03-04 | day (day) |  | yes |
| P002-D009 | nephrology_visit | hemoglobin | 11.30 | 11.3 | 2025-01 | month (month) | yes | yes |
| P002-D009 | nephrology_visit | hemoglobin | 10.70 | 10.7 | 2025-01-11 | day (day_no_year) | yes | yes |
| P002-D009 | nephrology_visit | creatinine | 2.10 | 2.10 | 2025-03-04 | day (day) |  | yes |
| P002-D009 | nephrology_visit | creatinine | 3.33 | 3.33 | 2025-01 | month (month) | yes | yes |
| P002-D009 | nephrology_visit | egfr | 34.00 | 34 | 2025-03-04 | day (day) |  | yes |
| P002-D009 | nephrology_visit | egfr | 35.00 | 35 | 2024-10-29 | day (day_no_year) | yes | yes |
| P002-D009 | nephrology_visit | egfr | 36.00 | 36 | 2024-07-17 | day (day) | yes | yes |
| P002-D009 | nephrology_visit | urea | 81.00 | 81 | 2025-03-04 | day (day) |  | yes |
| P002-D009 | nephrology_visit | sodium | 136.00 | 136 | 2025-03-04 | day (day) |  | yes |
| P002-D009 | nephrology_visit | potassium | 4.80 | 4.8 | 2025-03-04 | day (day) |  | yes |
| P002-D009 | nephrology_visit | bicarbonate | 23.00 | 23 | 2025-03-04 | day (day) |  | yes |
| P002-D009 | nephrology_visit | phosphorus | 3.20 | 3.2 | 2025-03-04 | day (day) |  | yes |
| P002-D009 | nephrology_visit | albumin | 3.70 | 3.7 | 2025-03-04 | day (day) |  | yes |
| P002-D009 | nephrology_visit | hba1c | 8.40 | 8.4 | 2025-03-04 | day (day) |  | yes |
| P002-D009 | nephrology_visit | glucose | 172.00 | 172 | 2025-03-04 | day (day) |  | yes |
| P002-D009 | nephrology_visit | ldl | 44.00 | 44 | 2025-03-04 | day (day) |  | yes |
| P002-D010 | family_doctor_note | creatinine | 2.79 | 2.79 | 2025-07-02 | day (doc) |  | yes |
| P002-D010 | family_doctor_note | uric_acid | 5.40 | 5.4 | 2025-07-02 | day (doc) |  | yes |
| P002-D012 | nephrology_visit | hemoglobin | 11.80 | 11.8 | 2025-09-05 | day (day) |  | yes |
| P002-D012 | nephrology_visit | creatinine | 2.22 | 2.22 | 2025-09-05 | day (day) |  | yes |
| P002-D012 | nephrology_visit | creatinine | 2.79 | 2.79 | 2025-07-02 | day (month) | yes | yes |
| P002-D012 | nephrology_visit | creatinine | 2.10 | 2.10 | 2025-03-04 | day (month_no_year) | yes | yes |
| P002-D012 | nephrology_visit | urea | 94.00 | 94 | 2025-09-05 | day (day) |  | yes |
| P002-D012 | nephrology_visit | sodium | 137.00 | 137 | 2025-09-05 | day (day) |  | yes |
| P002-D012 | nephrology_visit | potassium | 4.80 | 4.8 | 2025-09-05 | day (day) |  | yes |
| P002-D012 | nephrology_visit | potassium | 5.10 | 5.1 | 2025-07 | month (month) | yes | yes |
| P002-D012 | nephrology_visit | calcium | 9.30 | 9.3 | 2025-09-05 | day (day) |  | yes |
| P002-D012 | nephrology_visit | albumin | 3.90 | 3.9 | 2025-09-05 | day (day) |  | yes |
| P002-D012 | nephrology_visit | ldl | 39.00 | 39 | 2025-09-05 | day (day) |  | yes |
| P002-D012 | nephrology_visit | uric_acid | 5.90 | 5.9 | 2025-09-05 | day (day) |  | yes |
| P002-D012 | nephrology_visit | platelets | 243.00 | 243 | 2025-09-05 | day (day) |  | yes |
| P002-D016 | nephrology_visit | hemoglobin | 11.80 | 11.8 | 2025-11-30 | day (day) |  | yes |
| P002-D016 | nephrology_visit | creatinine | 2.35 | 2.35 | 2025-11-30 | day (day) |  | yes |
| P002-D016 | nephrology_visit | creatinine | 2.22 | 2.22 | 2025-11-18 | day (day_no_year) | yes | yes |
| P002-D016 | nephrology_visit | creatinine | 2.22 | 2.22 | 2025-09-05 | day (day) | yes | yes |
| P002-D016 | nephrology_visit | creatinine | 2.79 | 2.79 | 2025-07-02 | day (month) | yes | yes |
| P002-D016 | nephrology_visit | egfr | 30.00 | 30 | 2025-11-30 | day (day) |  | yes |
| P002-D016 | nephrology_visit | potassium | 4.90 | 4.9 | 2025-11-30 | day (day) |  | yes |
| P002-D016 | nephrology_visit | bicarbonate | 24.00 | 24 | 2025-11-30 | day (day) |  | yes |
| P002-D016 | nephrology_visit | calcium | 9.10 | 9.1 | 2025-11-30 | day (day) |  | yes |
| P002-D016 | nephrology_visit | phosphorus | 3.10 | 3.1 | 2025-11-30 | day (day) |  | yes |
| P002-D016 | nephrology_visit | albumin | 3.70 | 3.7 | 2025-11-30 | day (day) |  | yes |
| P002-D016 | nephrology_visit | ldl | 42.00 | 42 | 2025-11-30 | day (day) |  | yes |
| P002-D016 | nephrology_visit | ferritin | 191.00 | 191 | 2025-11-30 | day (day) |  | yes |
| P002-D016 | nephrology_visit | platelets | 288.00 | 288 | 2025-11-30 | day (day) |  | yes |
| P002-D018 | nephrology_visit | hemoglobin | 11.90 | 11.9 | 2026-09-06 | day (day_no_year) |  | yes |
| P002-D018 | nephrology_visit | creatinine | 2.42 | 2.42 | 2026-09-06 | day (day_no_year) |  | yes |
| P002-D018 | nephrology_visit | creatinine | 2.41 | 2.41 | 2026-01-15 | day (month) | yes | yes |
| P002-D018 | nephrology_visit | creatinine | 2.35 | 2.35 | 2025-11-30 | day (day) | yes | yes |
| P002-D018 | nephrology_visit | urea | 95.00 | 95 | 2026-09-06 | day (day_no_year) |  | yes |
| P002-D018 | nephrology_visit | potassium | 4.60 | 4.6 | 2026-09-06 | day (day_no_year) |  | yes |
| P002-D018 | nephrology_visit | potassium | 4.60 | 4.6 | 2026-01-15 | day (month) | yes | yes |
| P002-D018 | nephrology_visit | potassium | 4.90 | 4.9 | 2025-11-30 | day (month) | yes | yes |

(first 80 narrative mentions shown; lab-report tables parse trivially and are all correct on dev)

## Medications: extractor vs ground truth

| Drug | Active at end: pred / GT | Start pred (window, source) | Start GT | Stop pred (window, source) | Stop GT |
|---|---|---|---|---|---|
| amlodipine | true / true | - | 2017-05-14 (baseline) | - | - |
| atorvastatin | true / true | - | 2017-12-23 (baseline) | - | - |
| glargine | true / true | - | 2017-12-23 (baseline) | - | - |
| metformin | false / false | - | 2017-12-23 (baseline) | 2026-09-16 [2026-09-16..2026-09-16] rec_stop | 2026-09-16 (eGFR<30) |
| ramipril | true / true | - | 2017-12-23 (baseline) | - | - |
| tamsulosin | true / true | - | 2017-01-13 (baseline) | - | - |
| tiotropium | true / true | - | 2017-08-31 (baseline) | - | - |
| empagliflozin | true / true | 2024-11-18 [2024-11-18..2024-11-18] rec_start | 2024-11-18 (CKD) | - | - |
| naproxen | false / false | 2025-06-25 [2025-06-18..2025-07-02] taken | 2025-06-26 (gout flare (community)) | 2025-07-09 [2025-07-02..2025-09-23] course_end | 2025-07-04 (AKI) |

## Events

| Type | Extracted date (precision) | Relevance | GT date | GT relevance |
|---|---|---|---|---|
| hip_fracture | 1998 (year) | unrelated | 1998-06-21 | unrelated |
| hernia | 2015-06-28 (day) | unrelated | 2015-06-28 | unrelated |
| dental | 2019-01-10 (day) | unrelated | 2019-01-10 | unrelated |
| urosepsis | 2025-01-17 (day) | renal | 2025-01-11 | renal |
| gout_nsaid | 2025-07-02 (day) | renal | 2025-07-02 | renal |

## Diagnoses (ICD) found / GT

- 250.40 DM2 WITH RENAL MANIFESTATIONS (renal): found
- 600.00 BENIGN PROSTATIC HYPERPLASIA (unrelated): found
- 496 CHRONIC OBSTRUCTIVE PULMONARY DISEASE (unrelated): found
- 401.9 ESSENTIAL HYPERTENSION (related): found
- 250.00 DIABETES MELLITUS TYPE 2 (related): found

## CKD stage

extracted {"stage":"4","alb":null} vs GT 4
