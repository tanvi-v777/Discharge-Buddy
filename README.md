# 🏥 Discharge Buddy

**Plain-English hospital discharge guides paired with deterministic medication dosage verification.**

Discharge Buddy translates complex, jargon-heavy hospital discharge summaries into clear, 6th-grade patient recovery plans—while automatically cross-checking every extracted medication and dosage against the original source text with **Green** and **Red** safety badges.

---

## ✨ Key Features

* **Plain-English Clinical Translation (`translate.py`):** Converts unstructured discharge notes into four structured, patient-friendly sections: *What Happened*, *Daily Medication Schedule*, *When to Call a Doctor or Go to the ER*, and *Next Steps & Follow-Up*.
* **Deterministic Dosage Safety Auditor (`auditor.py`):** Independent regex and unit-normalization verification engine that checks every AI-extracted medication and dose directly against the original discharge summary:
  * 🟢 **Verified Match:** Medication and numeric dosage confirmed in the original note.
  * 🔴 **Check Original Note:** Dosage mismatch, complex multi-week taper, or qualitative instruction flagged for human review.
* **Live Readability & Handout Export (`app.py`):** Computes real-time Flesch-Kincaid reading grade improvements (`textstat`), includes an interactive **9999 mg Demo Safety Test** toggle, and exports a downloadable `.txt` patient handout.
* **Stateless RAM-Only Processing:** Uploaded PDFs (`pypdf`) and pasted notes are processed strictly in temporary memory with zero patient data stored or logged.
* **15-Case Clinical Evaluation Suite (`evaluate.py`):** Benchmarks reading-level drop, active medication recall, dosage match rate, and synthetic error catch rate across 15 anonymized clinical discharge notes (`data/sample_notes.json`).

---

## 📁 Project Structure

```text
Discharge-Buddy/
├── app.py                 # Streamlit web application & UI
├── translate.py           # OpenAI structured JSON clinical translator
├── auditor.py             # Deterministic medication & dosage verifier
├── evaluate.py            # 15-case automated benchmark script
├── requirements.txt       # Python dependencies
├── .gitignore             # Excludes .env and .venv from Git
└── data/
    ├── sample_notes.json  # 15 anonymized hospital discharge notes
    └── results.json       # Generated evaluation benchmark metrics

---

## AI Usage disclaimer
The ideation was done entirely by me, code was written using Gemini Hydrogen model, verified and debugged by me. The logo and user interface were completely designed and executed by me.
