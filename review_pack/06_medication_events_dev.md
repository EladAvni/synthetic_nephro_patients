# Medication start/stop: predicted vs ground truth (dev, first 60 each)

Only events after the first document; baseline starts excluded. "in window" = GT date inside the extractor window; "pt30" = point estimate within 30 days.

| Patient | Drug | Action | GT date (reason) | Predicted point | Window | Source | In window | pt30 |
|---|---|---|---|---|---|---|---|---|
| P001 | etoricoxib | start | 2024-04-26 (post-op pain) | 2024-04-21 | 2024-04-21..2024-05-05 | rx | yes | yes |
| P001 | etoricoxib | stop | 2024-06-14 (stopped) | 2024-04-28 | 2024-04-21..2024-12-03 | course_end | yes | **no** |
| P002 | empagliflozin | start | 2024-11-18 (CKD) | 2024-11-18 | 2024-11-18..2024-11-18 | rec_start | yes | yes |
| P002 | naproxen | start | 2025-06-26 (gout flare (community)) | 2025-06-25 | 2025-06-18..2025-07-02 | taken | yes | yes |
| P002 | naproxen | stop | 2025-07-04 (AKI) | 2025-07-09 | 2025-07-02..2025-09-23 | course_end | yes | yes |
| P002 | metformin | stop | 2026-09-16 (eGFR<30) | 2026-09-16 | 2026-09-16..2026-09-16 | rec_stop | yes | yes |
| P003 | metformin | stop | 2021-03-02 (eGFR<30) | 2021-03-02 | 2021-03-02..2021-03-02 | rec_stop | yes | yes |
| P003 | empagliflozin | start | 2021-03-02 (CKD) | 2021-03-02 | 2021-03-02..2021-03-02 | rec_start | yes | yes |
| P003 | alfacalcidol | start | 2025-10-06 (PTH>250) | 2025-10-06 | 2025-10-06..2025-10-06 | rec_start | yes | yes |
| P003 | valacyclovir | start | 2026-02-21 (zoster) | 2026-02-21 | 2026-02-21..2026-03-07 | rx | yes | yes |
| P003 | valacyclovir | stop | 2026-02-28 (course completed) | 2026-02-28 | 2026-02-21..2026-06-27 | course_end | yes | yes |
| P004 | alfacalcidol | start | 2025-05-02 (PTH>250) | 2025-05-02 | 2025-05-02..2025-05-02 | rec_start | yes | yes |
| P004 | apixaban | start | 2025-08-18 (new AF) | 2025-08-18 | 2025-08-18..2025-09-01 | rx | yes | yes |
| P004 | bisoprolol | start | 2025-08-18 (new AF) | 2025-08-18 | 2025-08-18..2025-09-01 | rx | yes | yes |
| P005 | etoricoxib | start | 2024-03-13 (post-op pain) | 2024-03-08 | 2024-03-08..2024-03-22 | rx | yes | yes |
| P005 | etoricoxib | stop | 2024-04-13 (stopped) | 2024-03-15 | 2024-03-08..2024-12-27 | course_end | yes | yes |
| P005 | metformin | stop | 2024-12-27 (eGFR<30) | 2024-12-27 | 2024-12-27..2024-12-27 | rec_stop | yes | yes |
| P007 | apixaban | start | 2021-06-28 (new AF) | 2021-06-28 | 2021-06-28..2021-07-12 | rx | yes | yes |
| P007 | bisoprolol | start | 2021-06-28 (new AF) | 2021-06-28 | 2021-06-28..2021-07-12 | rx | yes | yes |
| P008 | dapagliflozin | start | 2025-10-14 (CKD) | 2025-10-14 | 2025-10-14..2025-10-14 | rec_start | yes | yes |
| P010 | valacyclovir | start | 2021-05-15 (zoster) | 2021-05-15 | 2021-05-15..2021-05-29 | rx | yes | yes |
| P010 | valacyclovir | stop | 2021-05-22 (course completed) | 2021-05-22 | 2021-05-15..2022-04-05 | course_end | yes | yes |
| P011 | dapagliflozin | start | 2022-07-26 (CKD) | 2022-07-26 | 2022-07-26..2022-07-26 | rec_start | yes | yes |
| P012 | b12 | start | 2022-07-10 (post-bariatric) | 2022-06-10 | 2022-06-10..2022-06-24 | rx | **no** | yes |
| P012 | empagliflozin | start | 2024-05-31 (CKD) | 2024-05-31 | 2024-05-31..2024-05-31 | rec_start | yes | yes |
| P012 | apixaban | start | 2025-02-20 (new AF) | 2025-02-20 | 2025-02-20..2025-03-06 | rx | yes | yes |
| P012 | bisoprolol | start | 2025-02-20 (new AF) | 2025-02-20 | 2025-02-20..2025-03-06 | rx | yes | yes |
| P013 | b12 | start | 2016-08-18 (post-bariatric) | 2016-07-19 | 2016-07-19..2016-08-02 | rx | **no** | yes |
| P013 | alfacalcidol | start | 2023-03-09 (PTH>250) | 2023-03-09 | 2023-03-09..2023-03-09 | rec_start | yes | yes |
| P014 | metformin | stop | 2019-10-18 (eGFR<30) | 2019-10-18 | 2019-10-18..2019-10-18 | rec_stop | yes | yes |
| P014 | alfacalcidol | start | 2026-08-21 (PTH>250) | 2026-08-21 | 2026-08-21..2026-08-21 | rec_start | yes | yes |
| P015 | empagliflozin | start | 2021-11-15 (CKD) | 2021-11-15 | 2021-11-15..2021-11-15 | rec_start | yes | yes |
| P016 | etoricoxib | start | 2025-02-13 (post-op pain) | 2025-02-08 | 2025-02-08..2025-02-22 | rx | yes | yes |
| P016 | etoricoxib | stop | 2025-03-02 (stopped) | 2025-02-15 | 2025-02-08..2025-05-10 | course_end | yes | yes |
| P017 | empagliflozin | start | 2024-02-07 (CKD) | 2024-02-07 | 2024-02-07..2024-02-07 | rec_start | yes | yes |
| P017 | metformin | stop | 2024-12-02 (eGFR<30) | 2024-12-02 | 2024-12-02..2024-12-02 | rec_stop | yes | yes |
| P017 | alfacalcidol | start | 2026-05-23 (PTH>250) | 2026-05-23 | 2026-05-23..2026-05-23 | rec_start | yes | yes |
| P018 | empagliflozin | start | 2024-09-21 (CKD) | 2024-09-21 | 2024-09-21..2024-09-21 | rec_start | yes | yes |
| P018 | valacyclovir | start | 2024-12-04 (zoster) | 2024-12-04 | 2024-12-04..2024-12-18 | rx | yes | yes |
| P018 | valacyclovir | stop | 2024-12-11 (course completed) | 2024-12-11 | 2024-12-04..2025-03-24 | course_end | yes | yes |
| P019 | metformin | stop | 2020-07-31 (eGFR<30) | 2020-07-31 | 2020-07-31..2020-07-31 | rec_stop | yes | yes |
| P019 | alfacalcidol | start | 2026-08-19 (PTH>250) | 2026-08-19 | 2026-08-19..2026-08-19 | rec_start | yes | yes |
| P024 | naproxen | start | 2022-11-02 (gout flare (community)) | 2022-11-01 | 2022-10-25..2022-11-08 | taken | yes | yes |
| P024 | naproxen | stop | 2022-11-10 (AKI) | 2022-11-15 | 2022-11-08..2022-12-18 | course_end | yes | yes |
| P024 | empagliflozin | start | 2026-10-27 (CKD) | 2026-10-27 | 2026-10-27..2026-10-27 | rec_start | yes | yes |
| P025 | valacyclovir | start | 2022-09-28 (zoster) | 2022-09-28 | 2022-09-28..2022-10-12 | rx | yes | yes |
| P025 | valacyclovir | stop | 2022-10-05 (course completed) | 2022-10-05 | 2022-09-28..2023-10-04 | course_end | yes | yes |
| P027 | metformin | stop | 2026-11-24 (eGFR<30) | 2026-11-24 | 2026-11-24..2026-11-24 | rec_stop | yes | yes |
| P028 | dapagliflozin | start | 2021-07-09 (CKD) | 2021-07-09 | 2021-07-09..2021-07-09 | rec_start | yes | yes |
| P029 | metformin | stop | 2022-08-17 (eGFR<30) | 2022-08-17 | 2022-08-17..2022-08-17 | rec_stop | yes | yes |
| P029 | empagliflozin | start | 2022-08-17 (CKD) | 2022-08-17 | 2022-08-17..2022-08-17 | rec_start | yes | yes |
| P029 | naproxen | start | 2024-05-12 (gout flare (community)) | 2024-05-11 | 2024-05-04..2024-05-18 | taken | yes | yes |
| P029 | naproxen | stop | 2024-05-20 (AKI) | 2024-05-25 | 2024-05-18..2024-07-18 | course_end | yes | yes |
| P029 | alfacalcidol | start | 2026-08-10 (PTH>250) | 2026-08-10 | 2026-08-10..2026-08-10 | rec_start | yes | yes |
| P030 | b12 | start | 2018-04-28 (post-bariatric) | 2018-03-29 | 2018-03-29..2018-04-12 | rx | **no** | yes |
| P030 | alfacalcidol | start | 2021-10-20 (PTH>250) | 2021-10-20 | 2021-10-20..2021-10-20 | rec_start | yes | yes |
| P031 | naproxen | start | 2023-12-31 (gout flare (community)) | 2023-12-30 | 2023-12-23..2024-01-06 | taken | yes | yes |
| P031 | naproxen | stop | 2024-01-08 (AKI) | 2024-01-13 | 2024-01-06..2025-12-11 | course_end | yes | yes |
| P033 | empagliflozin | start | 2025-02-02 (CKD) | 2025-02-02 | 2025-02-02..2025-02-02 | rec_start | yes | yes |
| P033 | metformin | stop | 2026-04-17 (eGFR<30) | 2026-04-17 | 2026-04-17..2026-04-17 | rec_stop | yes | yes |
| P033 | apixaban | start | 2026-09-26 (new AF) | 2026-09-26 | 2026-09-26..2026-10-10 | rx | yes | yes |
| P033 | bisoprolol | start | 2026-09-26 (new AF) | 2026-09-26 | 2026-09-26..2026-10-10 | rx | yes | yes |
| P034 | b12 | start | 2016-09-10 (post-bariatric) | 2016-08-11 | 2016-08-11..2016-08-25 | rx | **no** | yes |
| P034 | metformin | stop | 2019-07-30 (eGFR<30) | 2019-07-30 | 2019-07-30..2019-07-30 | rec_stop | yes | yes |
| P034 | alfacalcidol | start | 2025-07-18 (PTH>250) | 2025-07-18 | 2025-07-18..2025-07-18 | rec_start | yes | yes |
| P034 | naproxen | start | 2025-08-13 (gout flare (community)) | 2025-08-12 | 2025-08-05..2025-08-19 | taken | yes | yes |
| P034 | naproxen | stop | 2025-08-21 (AKI) | 2025-08-26 | 2025-08-19..2025-11-17 | course_end | yes | yes |
| P035 | b12 | start | 2017-11-04 (post-bariatric) | 2017-10-05 | 2017-10-05..2017-10-19 | rx | **no** | yes |
| P035 | alfacalcidol | start | 2020-11-11 (PTH>250) | 2020-11-11 | 2020-11-11..2020-11-11 | rec_start | yes | yes |
| P035 | darbepoetin | start | 2025-04-19 (Hb<10) | 2025-04-19 | 2025-04-19..2025-04-19 | rec_start | yes | yes |
| P036 | b12 | start | 2018-08-16 (post-bariatric) | 2018-07-17 | 2018-07-17..2018-07-31 | rx | **no** | yes |
| P036 | dapagliflozin | start | 2025-07-07 (CKD) | 2025-07-07 | 2025-07-07..2025-07-07 | rec_start | yes | yes |
| P036 | etoricoxib | start | 2025-12-12 (post-op pain) | 2025-12-07 | 2025-12-07..2025-12-21 | rx | yes | yes |
| P036 | etoricoxib | stop | 2025-12-30 (stopped) | 2025-12-14 | 2025-12-07..2026-01-09 | course_end | yes | yes |
| P037 | naproxen | start | 2022-08-04 (gout flare (community)) | 2022-08-03 | 2022-07-27..2022-08-10 | taken | yes | yes |
| P037 | naproxen | stop | 2022-08-12 (AKI) | 2022-08-17 | 2022-08-10..2024-06-18 | course_end | yes | yes |
| P040 | apixaban | start | 2022-04-23 (new AF) | 2022-04-23 | 2022-04-23..2022-05-07 | rx | yes | yes |
| P040 | bisoprolol | start | 2022-04-23 (new AF) | 2022-04-23 | 2022-04-23..2022-05-07 | rx | yes | yes |
| P040 | etoricoxib | start | 2026-05-29 (post-op pain) | 2026-05-24 | 2026-05-24..2026-06-07 | rx | yes | yes |
| P040 | etoricoxib | stop | 2026-07-04 (stopped) | 2026-05-31 | 2026-05-24..2026-09-04 | course_end | yes | **no** |
| P040 | alfacalcidol | start | 2026-09-04 (PTH>250) | 2026-09-04 | 2026-09-04..2026-09-04 | rec_start | yes | yes |
| P041 | b12 | start | 2015-12-07 (post-bariatric) | 2015-11-07 | 2015-11-07..2015-11-21 | rx | **no** | yes |
| P041 | empagliflozin | start | 2022-09-23 (CKD) | 2022-09-23 | 2022-09-23..2022-09-23 | rec_start | yes | yes |
| P041 | etoricoxib | start | 2025-04-09 (post-op pain) | 2025-04-04 | 2025-04-04..2025-04-18 | rx | yes | yes |
| P041 | etoricoxib | stop | 2025-05-18 (stopped) | 2025-04-11 | 2025-04-04..2025-05-29 | course_end | yes | **no** |
| P042 | naproxen | start | 2023-05-04 (gout flare (community)) | 2023-05-03 | 2023-04-26..2023-05-10 | taken | yes | yes |
| P042 | naproxen | stop | 2023-05-12 (AKI) | 2023-05-17 | 2023-05-10..2023-08-03 | course_end | yes | yes |
| P046 | metformin | stop | 2025-03-10 (eGFR<30) | 2025-03-10 | 2025-03-10..2025-03-10 | rec_stop | yes | yes |
| P047 | metformin | stop | 2026-05-29 (eGFR<30) | 2026-05-29 | 2026-05-29..2026-05-29 | rec_stop | yes | yes |
| P048 | valacyclovir | stop | 2025-04-27 (course completed) | 2025-04-27 | 2025-04-20..2026-06-10 | course_end | yes | yes |
| P049 | metformin | stop | 2024-09-08 (eGFR<30) | 2024-09-08 | 2024-09-08..2024-09-08 | rec_stop | yes | yes |
| P050 | metformin | stop | 2024-04-15 (eGFR<30) | 2024-04-15 | 2024-04-15..2024-04-15 | rec_stop | yes | yes |
| P051 | metformin | stop | 2019-10-27 (eGFR<30) | 2019-10-27 | 2019-10-27..2019-10-27 | rec_stop | yes | yes |
| P053 | naproxen | stop | 2023-12-03 (AKI) | 2023-12-08 | 2023-12-01..2024-01-23 | course_end | yes | yes |
| P056 | naproxen | stop | 2020-08-31 (AKI) | 2020-09-05 | 2020-08-29..2022-09-07 | course_end | yes | yes |
| P058 | etoricoxib | stop | 2025-09-27 (stopped) | 2025-09-12 | 2025-09-05..2025-12-23 | course_end | yes | yes |
| P060 | valacyclovir | stop | 2024-07-28 (course completed) | 2024-07-28 | 2024-07-21..2024-10-18 | course_end | yes | yes |
| P060 | metformin | stop | 2025-11-20 (eGFR<30) | 2025-11-20 | 2025-11-20..2025-11-20 | rec_stop | yes | yes |
| P063 | metformin | stop | 2026-07-30 (eGFR<30) | 2026-07-30 | 2026-07-30..2026-07-30 | rec_stop | yes | yes |
| P065 | naproxen | stop | 2025-12-26 (AKI) | 2025-12-31 | 2025-12-24..2026-02-07 | course_end | yes | yes |
| P067 | metformin | stop | 2019-08-11 (eGFR<30) | 2019-08-11 | 2019-08-11..2019-08-11 | rec_stop | yes | yes |
| P068 | etoricoxib | stop | 2025-05-25 (stopped) | 2025-04-03 | 2025-03-27..2025-12-21 | course_end | yes | **no** |
| P068 | naproxen | stop | 2025-03-29 (AKI) | 2025-04-03 | 2025-03-27..2025-12-21 | course_end | yes | yes |
| P070 | metformin | stop | 2022-08-01 (eGFR<30) | 2022-08-01 | 2022-08-01..2022-08-01 | rec_stop | yes | yes |
| P071 | naproxen | stop | 2023-05-09 (AKI) | 2023-05-14 | 2023-05-07..2024-08-03 | course_end | yes | yes |
| P072 | metformin | stop | 2023-08-14 (eGFR<30) | 2023-08-14 | 2023-08-14..2023-08-14 | rec_stop | yes | yes |
| P072 | etoricoxib | stop | 2024-10-02 (stopped) | 2024-08-28 | 2024-08-21..2024-10-24 | course_end | yes | **no** |
| P075 | etoricoxib | stop | 2025-12-03 (stopped) | 2026-01-10 | 2025-11-22..2026-02-28 | dropped_from_list | yes | **no** |
| P076 | valacyclovir | stop | 2026-09-29 (course completed) | 2026-09-29 | 2026-09-22..2026-10-05 | course_end | yes | yes |
| P077 | naproxen | stop | 2022-04-01 (AKI) | 2022-04-06 | 2022-03-30..2022-12-12 | course_end | yes | yes |
| P078 | metformin | stop | 2023-03-24 (eGFR<30) | 2023-03-24 | 2023-03-24..2023-03-24 | rec_stop | yes | yes |
| P082 | valacyclovir | stop | 2024-10-05 (course completed) | 2024-10-05 | 2024-09-28..2024-10-24 | course_end | yes | yes |
| P086 | etoricoxib | stop | 2026-08-10 (stopped) | 2026-07-05 | 2026-06-28..2026-09-04 | course_end | yes | **no** |
| P088 | etoricoxib | stop | 2023-01-02 (stopped) | 2022-12-10 | 2022-12-03..2025-01-09 | course_end | yes | yes |
| P089 | naproxen | stop | 2021-11-21 (AKI) | 2021-11-26 | 2021-11-19..2024-02-15 | course_end | yes | yes |
| P090 | etoricoxib | stop | 2023-07-27 (stopped) | 2023-06-16 | 2023-06-09..2024-05-03 | course_end | yes | **no** |
| P094 | metformin | stop | 2024-11-18 (eGFR<30) | 2024-11-18 | 2024-11-18..2024-11-18 | rec_stop | yes | yes |
| P095 | metformin | stop | 2021-04-02 (eGFR<30) | 2021-04-02 | 2021-04-02..2021-04-02 | rec_stop | yes | yes |
| P097 | etoricoxib | stop | 2023-07-29 (stopped) | 2023-06-11 | 2023-06-04..2023-10-10 | course_end | yes | **no** |
| P098 | etoricoxib | stop | 2022-08-04 (stopped) | 2022-07-15 | 2022-07-08..2023-01-07 | course_end | yes | yes |
