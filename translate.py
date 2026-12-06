import os
import json
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI

# Load your hidden API key from .env
env_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=env_path)

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY"),
)

SYSTEM_PROMPT = """
You are a helpful medical translator for patients leaving the hospital.
Rewrite the doctor's discharge note into simple, clear, 6th-to-8th-grade English.
Rules:
1. Replace all medical abbreviations (like BID, PO, PRN, OD, QID, SOB) with everyday words.
2. NEVER change any medicine names or numbers (doses like 500mg or 40mg must stay exact).
3. Return ONLY valid JSON with this exact structure—no extra text or markdown:
{
  "simple_summary": "2-3 short sentences explaining why they were in the hospital and how they are doing now.",
  "medications": [
    {
      "name": "Exact medicine name from note",
      "dose": "Exact dose number and unit (e.g. 500 mg)",
      "instructions": "Simple instructions on when and how to take it (e.g. Take 1 pill twice a day with meals)",
      "purpose": "Simple reason for taking it"
    }
  ],
  "warning_signs": [
    "Simple bullet points on when to call the doctor or go back to the ER"
  ],
  "follow_up": "Simple sentence about next doctor visit or tests"
}
"""

def simplify_note(raw_note: str) -> dict:
    response = client.chat.completions.create(
        model="nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Translate this discharge note:\n\n{raw_note}"}
        ],
        temperature=0.2,  # Low temperature keeps numbers accurate and prevents creativity
        max_tokens=4000,
        extra_body={"reasoning": {"effort": "none"}},
    )
    msg = response.choices[0].message
    if not msg.content:
        raise ValueError(
            f"Empty model response (finish_reason={response.choices[0].finish_reason}, refusal={getattr(msg, 'refusal', None)})"
        )

    content = msg.content.strip()
    
    # Clean up markdown code fences if the model wraps JSON in ```json ... ```
    if content.startswith("```"):
        content = content.split("```")[1]
        if content.startswith("json"):
            content = content[4:]
        content = content.strip()
        
    return json.loads(content)

# --- Quick Test ---
if __name__ == "__main__":
    sample = "Patient discharged on Tab Metformin 500mg PO BID with meals and Tab Furosemide 40mg PO OD in the morning. Return to ED if SOB worsens."
    result = simplify_note(sample)
    print(json.dumps(result, indent=2))