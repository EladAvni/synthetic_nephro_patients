# Synthetic nephrology patients: hospital "librarian" sandbox

**All data here is fictional.** Patients, ID numbers, doctors, the hospital and the clinical courses were all generated. The values are only roughly plausible. Use them for software testing only.

## Contents

- `patients/P001 … P050/`
  - `documents/*.txt`: each document as plain text, named `date_type_id`. There are 10–29 documents per patient: nephrology visits, lab reports from three vendor formats, discharge letters, ED notes, imaging, family doctor visits, eye/skin/dental/ortho clinics.
  - `patient.json`: the same documents plus annotated `spans` (exact character offsets of lab names, values, units, dates, drugs, diagnoses, events) and a `ground_truth` section (labs, medication start/stop dates, diagnoses and events, each with a relevance label: renal / related / unrelated).
- `patients/index.csv`: a one-line summary per patient.
- `generate_patients.py`: the generator. `python3 generate_patients.py --n 2000 --seed 11 --out more_patients` makes more.
- `PROMPT_1_simulated_EMR.md`: the Claude Code prompt that builds the fake legacy hospital system.
- `PROMPT_2_extractor_and_model.md`: the Claude Code prompt that builds the extractor, the organizer and the small model.

## Difficulty built into the text

- Lab names in Hebrew and English with variants (קריאטינין / Creatinine / CREAT / Cr), and units that change by vendor (mg/dL vs µmol/L, g/dL vs g/L).
- Historical values inside sentences, with partial or relative dates: "(היה 1.88 באוגוסט, ב-01/11 2.24)", "לפני כחצי שנה", "בבדיקה הקודמת".
- Unrelated history mixed in with relevant history, for example a car accident, a sleeve gastrectomy or cataract surgery next to an AKI or an NSAID prescribed after a knee replacement.
- Medication changes driven by lab values: metformin stopped when eGFR is under 30; ESA, bicarbonate, binders and SGLT2 inhibitors started.
