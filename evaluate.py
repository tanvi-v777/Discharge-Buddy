import json
import time
from pathlib import Path
import textstat

# --- CONNECTIONS TO YOUR OTHER FILES ---
from translate import simplify_note
from auditor import check_medication

BASE_DIR = Path(__file__).parent
NOTES_PATH = BASE_DIR / "data" / "sample_notes.json"
RESULTS_PATH = BASE_DIR / "data" / "results.json"

def run_evaluation():
    with open(NOTES_PATH, "r", encoding="utf-8") as f:
        notes = json.load(f)

    before_grades = []
    after_grades = []
    total_expected_meds = 0
    matched_meds = 0
    green_verified = 0
    total_ai_meds = 0

    print(f"Running evaluation on {len(notes)} hospital notes...\n")

    for item in notes:
        raw_text = item["note"]
        expected = [m.lower() for m in item["expected_meds"]]
        total_expected_meds += len(expected)

        # 1. Reading grade BEFORE
        before_grade = textstat.flesch_kincaid_grade(raw_text)
        before_grades.append(before_grade)

        # 2. Call translate.py
        ai_out = simplify_note(raw_text)
        simple_text = ai_out.get("simple_summary", "")
        after_grade = textstat.flesch_kincaid_grade(simple_text)
        after_grades.append(after_grade)

        # 3. Check if expected meds were kept + run auditor.py
        ai_meds = ai_out.get("medications", [])
        ai_med_names = [m["name"].lower() for m in ai_meds]

        for exp_med in expected:
            if any(exp_med in ai_name for ai_name in ai_med_names):
                matched_meds += 1

        for med in ai_meds:
            total_ai_meds += 1
            audit = check_medication(raw_text, med["name"], med["dose"])
            if audit["status"] == "GREEN":
                green_verified += 1

        print(f"Note {item['id']} ({item['title']}): Grade {before_grade:.1f} -> {after_grade:.1f}")
        time.sleep(3)  # Small pause to respect OpenRouter free rate limits (20 req/min)

    # 4. Test the Auditor's Mistake-Catch Rate (5 synthetic broken doses)
    broken_tests = [
        ("Tab Metformin 500mg PO BID", "Metformin", "50 mg"),
        ("Tab Furosemide 40mg PO OD", "Furosemide", "400 mg"),
        ("Cap Cephalexin 500mg PO QID", "Cephalexin", "250 mg"),
        ("Tab Lisinopril 10mg PO OD", "Lisinopril", "100 mg"),
        ("Tab Atorvastatin 20mg PO HS", "Atorvastatin", "2 mg"),
    ]
    caught_errors = sum(
        1 for orig, name, bad_dose in broken_tests
        if check_medication(orig, name, bad_dose)["status"] == "RED"
    )

    # 5. Bundle report-card scores and save to data/results.json
    results = {
        "notes_evaluated": len(notes),
        "avg_grade_before": round(sum(before_grades) / len(before_grades), 1),
        "avg_grade_after": round(sum(after_grades) / len(after_grades), 1),
        "med_recall_pct": round((matched_meds / total_expected_meds) * 100, 1) if total_expected_meds else 0,
        "dose_green_pct": round((green_verified / total_ai_meds) * 100, 1) if total_ai_meds else 0,
        "error_catch_rate_pct": round((caught_errors / len(broken_tests)) * 100, 1),
        "caught_count": f"{caught_errors}/{len(broken_tests)}"
    }

    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print("\n--- FINAL REPORT CARD (Saved to data/results.json) ---")
    print(json.dumps(results, indent=2))

if __name__ == "__main__":
    run_evaluation()