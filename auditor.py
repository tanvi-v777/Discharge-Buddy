import re

def check_medication(original_note: str, med_name: str, ai_dose: str) -> dict:
    note_lower = original_note.lower()
    med_lower = med_name.lower()

    # 1. Check if the medicine name actually exists in the doctor's note
    if med_lower not in note_lower:
        return {
            "status": "RED",
            "reason": f"'{med_name}' was not found in the original doctor's note."
        }

    # 2. Extract numbers (like '500' from '500mg') from both texts
    ai_numbers = re.findall(r'\d+(?:\.\d+)?', ai_dose)
    
    # Look near the medicine name in the original note (within 40 characters)
    med_index = note_lower.find(med_lower)
    nearby_text = note_lower[max(0, med_index - 15) : med_index + 45]
    original_numbers = re.findall(r'\d+(?:\.\d+)?', nearby_text)

    # 3. Compare the numbers
    if ai_numbers and all(num in original_numbers for num in ai_numbers):
        return {"status": "GREEN", "reason": "Verified match with doctor's note."}
    else:
        return {
            "status": "RED",
            "reason": f"Dose mismatch! Summary says '{ai_dose}', doctor wrote '{nearby_text.strip()}'."
        }

# --- Quick Test ---
doctor_note = "Discharge Meds: Tab Metformin 500mg PO BID after meals."

print("Good summary:", check_medication(doctor_note, "Metformin", "500 mg twice a day"))
print("Broken dose: ", check_medication(doctor_note, "Metformin", "50 mg twice a day"))