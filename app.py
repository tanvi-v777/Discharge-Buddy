import json
from io import BytesIO
from pathlib import Path

import streamlit as st
import textstat
from pypdf import PdfReader

from auditor import check_medication
from translate import simplify_note

# ---------------------------------------------------------------------------
# Page Config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Discharge Buddy — Plain-English Recovery Guides",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="collapsed",
)

DATA_DIR = Path(__file__).parent / "data"
SAMPLES_PATH = DATA_DIR / "sample_notes.json"
RESULTS_PATH = DATA_DIR / "results.json"


# ---------------------------------------------------------------------------
# Data Loaders & Helpers
# ---------------------------------------------------------------------------
@st.cache_data
def load_samples() -> list[dict]:
    if SAMPLES_PATH.exists():
        with open(SAMPLES_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def load_results() -> dict | None:
    if RESULTS_PATH.exists():
        with open(RESULTS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return None


def extract_pdf_text(uploaded_file) -> str:
    reader = PdfReader(BytesIO(uploaded_file.getvalue()))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n".join(pages).strip()


def compute_grade(text: str) -> float:
    if not text or len(text.split()) < 5:
        return 0.0
    return round(float(textstat.flesch_kincaid_grade(text)), 1)


def build_handout_text(result: dict, audited_meds: list[dict], grade_before: float, grade_after: float) -> str:
    lines = [
        "DISCHARGE BUDDY — PATIENT RECOVERY GUIDE",
        "=" * 48,
        f"Reading Level: Grade {grade_before} -> Grade {grade_after}",
        "Disclaimer: Educational summary only. Always confirm doses with your doctor or pharmacist.",
        "",
        "1. WHAT HAPPENED",
        result.get("simple_summary", ""),
        "",
        "2. YOUR MEDICATIONS & SAFETY AUDIT",
    ]
    for item in audited_meds:
        med = item["med"]
        audit = item["audit"]
        badge = "VERIFIED MATCH" if audit["status"] == "GREEN" else "CHECK ORIGINAL NOTE"
        lines.append(f"- {med.get('name', 'Unknown')} ({med.get('dose', 'N/A')}) [{badge}]")
        lines.append(f"  How to take: {med.get('instructions', '')}")
        lines.append(f"  Why it helps: {med.get('purpose', '')}")
        lines.append(f"  Audit note: {audit.get('reason', '')}")
    lines.extend([
        "",
        "3. WHEN TO CALL A DOCTOR OR GO TO THE ER",
    ])
    for sign in result.get("warning_signs", []):
        lines.append(f"- {sign}")
    lines.extend([
        "",
        "4. NEXT STEPS & FOLLOW-UP",
        result.get("follow_up", ""),
    ])
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Session State Initialization
# ---------------------------------------------------------------------------
samples = load_samples()

if "nav_page" not in st.session_state:
    st.session_state["nav_page"] = "Home"
if "note_input" not in st.session_state:
    st.session_state["note_input"] = ""
if "active_title" not in st.session_state:
    st.session_state["active_title"] = ""
if "last_output" not in st.session_state:
    st.session_state["last_output"] = None
if "last_pdf_name" not in st.session_state:
    st.session_state["last_pdf_name"] = None
if "simulate_error" not in st.session_state:
    st.session_state["simulate_error"] = False


def run_translation_and_audit(raw_text: str, inject_fake_error: bool = False):
    cleaned = raw_text.strip()
    if not cleaned:
        st.warning("Please upload a PDF, choose a sample case, or paste a discharge note first.")
        return

    with st.spinner("Translating medical jargon and verifying every dosage..."):
        try:
            translated = simplify_note(cleaned)
        except Exception as exc:
            st.error(f"Translation error: {exc}. Check that OPENAI_API_KEY is set in your .env or Streamlit Secrets.")
            return

        meds = translated.get("medications", [])
        if inject_fake_error and meds:
            meds[0]["dose"] = "9999 mg"

        audited_meds = []
        for med in meds:
            audit_res = check_medication(
                cleaned,
                med.get("name", ""),
                med.get("dose", ""),
            )
            audited_meds.append({"med": med, "audit": audit_res})

        simplified_blob = " ".join([
            translated.get("simple_summary", ""),
            " ".join(m.get("instructions", "") + " " + m.get("purpose", "") for m in meds),
            " ".join(translated.get("warning_signs", [])),
            translated.get("follow_up", ""),
        ])

        grade_before = compute_grade(cleaned)
        grade_after = compute_grade(simplified_blob)

        st.session_state["last_output"] = {
            "raw_note": cleaned,
            "translated": translated,
            "audited_meds": audited_meds,
            "grade_before": grade_before,
            "grade_after": grade_after,
            "simulated_error": inject_fake_error,
        }


# ---------------------------------------------------------------------------
# Custom CSS Matching Your Mockup
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Playfair+Display:wght@700;800&display=swap');

    /* Global Canvas */
    html, body, [data-testid="stAppViewContainer"], .stApp {
        background-color: #F4F8F9 !important;
        font-family: 'DM Sans', sans-serif !important;
        color: #1A2B32 !important;
    }

    /* Hide default Streamlit chrome */
    #MainMenu, footer, header[data-testid="stHeader"] {
        visibility: hidden;
        height: 0;
    }

    .block-container {
        max-width: 1180px !important;
        padding-top: 1.25rem !important;
        padding-bottom: 3rem !important;
    }

    /* Brand Mark in Top-Left */
    .brand-lockup {
        display: flex;
        align-items: center;
        gap: 10px;
        padding-top: 4px;
    }
    .brand-badge {
        width: 40px;
        height: 40px;
        border-radius: 12px;
        background: #E1EFF2;
        border: 1.5px solid #2A7B88;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 20px;
    }
    .brand-name {
        font-family: 'Playfair Display', serif;
        font-weight: 700;
        font-size: 1.15rem;
        color: #1D353D;
        line-height: 1.1;
    }
    .brand-sub {
        font-size: 0.72rem;
        color: #5C727A;
        font-weight: 500;
    }

    /* Top Nav Buttons */
    div[data-testid="stHorizontalBlock"] .nav-btn button {
        border-radius: 999px !important;
        font-weight: 600 !important;
        font-size: 0.9rem !important;
        padding: 0.4rem 1.25rem !important;
        box-shadow: none !important;
    }

    /* Hero Banner */
    .hero-banner {
        background: linear-gradient(115deg, #1E333B 0%, #2C535E 52%, #3B6E79 100%);
        border-radius: 24px;
        padding: 2.6rem 3rem;
        margin-top: 0.75rem;
        margin-bottom: 1.85rem;
        position: relative;
        overflow: hidden;
        box-shadow: 0 12px 30px rgba(26, 48, 56, 0.10);
    }
    .hero-banner::after {
        content: "";
        position: absolute;
        right: -60px;
        top: -80px;
        width: 420px;
        height: 420px;
        border-radius: 50%;
        border: 1.5px solid rgba(255, 255, 255, 0.08);
        pointer-events: none;
    }
    .hero-banner::before {
        content: "";
        position: absolute;
        right: 30px;
        top: -30px;
        width: 300px;
        height: 300px;
        border-radius: 50%;
        border: 1.5px solid rgba(255, 255, 255, 0.06);
        pointer-events: none;
    }
    .hero-title {
        font-family: 'Playfair Display', serif !important;
        font-size: 3.1rem !important;
        font-weight: 800 !important;
        color: #FFFFFF !important;
        margin: 0 0 0.85rem 0 !important;
        letter-spacing: -0.02em;
        line-height: 1.08;
    }
    .hero-desc {
        font-size: 1.02rem;
        line-height: 1.62;
        color: #E6F0F2;
        max-width: 790px;
        margin: 0;
        font-weight: 400;
    }
    .hero-highlight {
        color: #6EE7D8;
        font-weight: 700;
    }

    /* Section Heading */
    .section-serif {
        font-family: 'Playfair Display', serif !important;
        font-size: 2.05rem !important;
        font-weight: 700 !important;
        color: #1D353D !important;
        margin: 0.25rem 0 1rem 0 !important;
        letter-spacing: -0.01em;
    }

    /* Left Panel Card & Awaiting Input State */
    .output-shell {
        background: #FFFFFF;
        border: 1px solid #E2ECEE;
        border-radius: 22px;
        padding: 2rem;
        min-height: 440px;
        box-shadow: 0 4px 18px rgba(24, 48, 56, 0.04);
    }
    .awaiting-box {
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        min-height: 360px;
        text-align: center;
        color: #5C727A;
    }
    .awaiting-title {
        font-size: 1.15rem;
        font-weight: 600;
        color: #364B52;
        margin-bottom: 0.35rem;
    }
    .awaiting-sub {
        font-size: 0.9rem;
        color: #7A8F96;
        max-width: 340px;
    }

    /* Right Action Cards (Upload file / Try sample) */
    .action-card {
        background: #FFFFFF;
        border: 1px solid #E2ECEE;
        border-radius: 20px;
        padding: 1.25rem 1.35rem;
        margin-bottom: 1rem;
        box-shadow: 0 4px 16px rgba(24, 48, 56, 0.04);
    }
    .action-header {
        display: flex;
        align-items: center;
        gap: 14px;
        margin-bottom: 0.75rem;
    }
    .icon-pill-teal {
        width: 44px;
        height: 44px;
        border-radius: 12px;
        background: #237A8B;
        color: #FFFFFF;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 1.25rem;
        flex-shrink: 0;
    }
    .icon-pill-soft {
        width: 44px;
        height: 44px;
        border-radius: 12px;
        background: #EDF4F6;
        color: #237A8B;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 1.25rem;
        flex-shrink: 0;
    }
    .action-title {
        font-size: 1.08rem;
        font-weight: 700;
        color: #1D353D;
        margin: 0;
    }
    .action-caption {
        font-size: 0.82rem;
        color: #6B8087;
        margin: 0;
    }

    /* Medication Cards & Safety Badges */
    .med-card {
        background: #F9FCFC;
        border: 1px solid #DCE8EB;
        border-radius: 16px;
        padding: 1.15rem 1.3rem;
        margin-bottom: 0.9rem;
    }
    .med-card-red {
        background: #FFF9F9;
        border: 1.5px solid #F3B8B8;
        border-radius: 16px;
        padding: 1.15rem 1.3rem;
        margin-bottom: 0.9rem;
    }
    .med-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 8px;
        margin-bottom: 0.45rem;
    }
    .med-title {
        font-size: 1.08rem;
        font-weight: 700;
        color: #1D353D;
    }
    .badge-green {
        background: #DCFCE7;
        color: #166534;
        border: 1px solid #86EFAC;
        padding: 0.22rem 0.72rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 700;
    }
    .badge-red {
        background: #FEE2E2;
        color: #991B1B;
        border: 1px solid #FCA5A5;
        padding: 0.22rem 0.72rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 700;
    }
    .med-detail {
        font-size: 0.93rem;
        color: #2E434A;
        margin: 0.2rem 0;
        line-height: 1.45;
    }
    .audit-reason {
        font-size: 0.8rem;
        color: #5C727A;
        margin-top: 0.45rem;
    }

    /* Summary & Warning Boxes */
    .info-block {
        background: #F4F9FA;
        border-left: 4px solid #237A8B;
        border-radius: 10px;
        padding: 0.95rem 1.15rem;
        margin-bottom: 1.1rem;
        font-size: 0.96rem;
        line-height: 1.55;
    }
    .warn-block {
        background: #FFFBEB;
        border-left: 4px solid #D97706;
        border-radius: 10px;
        padding: 0.95rem 1.15rem;
        margin-top: 1rem;
        margin-bottom: 1rem;
        font-size: 0.94rem;
    }
    .metric-pill-row {
        display: flex;
        gap: 12px;
        flex-wrap: wrap;
        margin-bottom: 1.1rem;
    }
    .metric-pill {
        background: #EDF5F7;
        border: 1px solid #D4E4E8;
        border-radius: 12px;
        padding: 0.55rem 0.95rem;
        font-size: 0.86rem;
        font-weight: 600;
        color: #1D353D;
    }

    /* Primary Teal Button Override */
    .stButton > button[kind="primary"] {
        background-color: #237A8B !important;
        color: #FFFFFF !important;
        border: none !important;
        border-radius: 14px !important;
        padding: 0.65rem 1.25rem !important;
        font-weight: 700 !important;
        font-size: 0.98rem !important;
    }
    .stButton > button[kind="primary"]:hover {
        background-color: #1B6270 !important;
    }
    .stButton > button[kind="secondary"] {
        background-color: #F4F8F9 !important;
        color: #1D353D !important;
        border: 1px solid #D5E3E6 !important;
        border-radius: 12px !important;
        font-weight: 600 !important;
    }
    .stButton > button[kind="secondary"]:hover {
        border-color: #237A8B !important;
        background-color: #E6F1F4 !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Top Navigation Bar (Matches Mockup Top Strip)
# ---------------------------------------------------------------------------
nav_left, nav_spacer, nav_home, nav_demo, nav_eval = st.columns([3.2, 4.2, 1.1, 1.1, 1.3])

with nav_left:
    st.markdown(
        """
        <div class="brand-lockup">
            <div class="brand-badge">🏥</div>
            <div>
                <div class="brand-name">Discharge Buddy</div>
                <div class="brand-sub">Safe Ward-to-Home Guide</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with nav_home:
    if st.button(
        "Home",
        key="nav_home_btn",
        type="primary" if st.session_state["nav_page"] == "Home" else "secondary",
        use_container_width=True,
    ):
        st.session_state["nav_page"] = "Home"
        st.rerun()

with nav_demo:
    if st.button(
        "Demo",
        key="nav_demo_btn",
        type="primary" if st.session_state["nav_page"] == "Demo" else "secondary",
        use_container_width=True,
    ):
        st.session_state["nav_page"] = "Demo"
        st.rerun()

with nav_eval:
    if st.button(
        "Evaluation",
        key="nav_eval_btn",
        type="primary" if st.session_state["nav_page"] == "Evaluation" else "secondary",
        use_container_width=True,
    ):
        st.session_state["nav_page"] = "Evaluation"
        st.rerun()


# ---------------------------------------------------------------------------
# Hero Banner (Identical Across Views)
# ---------------------------------------------------------------------------
st.markdown(
    """
    <div class="hero-banner">
        <h1 class="hero-title">Discharge Buddy</h1>
        <p class="hero-desc">
            Turn confusing hospital discharge paperwork into a plain-English home recovery plan in one click.
            Upload a PDF, paste your discharge note, or try a built-in clinical sample on the right, then hit
            <span class="hero-highlight">Translate &amp; Verify Safety</span>. Our automated safety auditor
            double-checks every prescribed dosage against your original note—all in temporary RAM with nothing saved.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)


# ===========================================================================
# PAGE 1 & 2: HOME / DEMO WORKSPACE
# ===========================================================================
if st.session_state["nav_page"] in ("Home", "Demo"):
    # If user clicked "Demo" in top nav and no output is loaded yet, preload Sample #1 automatically
    if st.session_state["nav_page"] == "Demo" and not st.session_state["note_input"] and samples:
        st.session_state["note_input"] = samples[0]["note"]
        st.session_state["active_title"] = samples[0]["title"]

    left_col, right_col = st.columns([1.65, 1.0], gap="large")

    # -----------------------------------------------------------------------
    # RIGHT COLUMN: Upload File + Try Sample + Note Editor + Run Button
    # -----------------------------------------------------------------------
    with right_col:
        # Card 1: Upload File
        st.markdown(
            """
            <div class="action-card">
                <div class="action-header">
                    <div class="icon-pill-teal">📤</div>
                    <div>
                        <p class="action-title">Upload file</p>
                        <p class="action-caption">Text-based hospital discharge PDF (RAM only)</p>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        uploaded_pdf = st.file_uploader(
            "Upload discharge PDF",
            type=["pdf"],
            label_visibility="collapsed",
            key="pdf_uploader",
        )
        if uploaded_pdf is not None and uploaded_pdf.name != st.session_state["last_pdf_name"]:
            extracted = extract_pdf_text(uploaded_pdf)
            st.session_state["last_pdf_name"] = uploaded_pdf.name
            if extracted:
                st.session_state["note_input"] = extracted
                st.session_state["active_title"] = f"Uploaded: {uploaded_pdf.name}"
                st.success(f"Loaded {uploaded_pdf.name} into editor below.")
            else:
                st.error("No selectable text found in this PDF. Please paste the discharge text manually below.")

        # Card 2: Try Sample
        st.markdown(
            """
            <div class="action-card" style="margin-top: 0.75rem;">
                <div class="action-header">
                    <div class="icon-pill-soft">📄</div>
                    <div>
                        <p class="action-title">Try sample</p>
                        <p class="action-caption">One-click anonymized clinical cases</p>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if samples:
            for sample in samples[:4]:
                short_label = sample["title"].replace(" Discharge", "")
                if st.button(f"📋 {short_label}", key=f"sample_btn_{sample['id']}", use_container_width=True):
                    st.session_state["note_input"] = sample["note"]
                    st.session_state["active_title"] = sample["title"]
                    st.rerun()

        # Discharge Note Text Box + Demo Safety Toggle + Primary Action
        with st.expander("📝 View or Paste Discharge Note Text", expanded=bool(st.session_state["note_input"])):
            if st.session_state["active_title"]:
                st.caption(f"Loaded case: **{st.session_state['active_title']}**")
            st.text_area(
                "Discharge Summary Text",
                key="note_input",
                height=210,
                placeholder="Paste raw hospital discharge summary here...",
                label_visibility="collapsed",
            )

        simulate_err = st.checkbox(
            "🧪 Demo Safety Test: Simulate AI dosage mistake (9999 mg)",
            key="simulate_error",
            help="Injects an artificial 9999 mg dosage into the first medication so you can watch the Red safety badge catch it live.",
        )

        if st.button("✨ Translate & Verify Safety", type="primary", use_container_width=True):
            run_translation_and_audit(st.session_state["note_input"], inject_fake_error=simulate_err)

    # -----------------------------------------------------------------------
    # LEFT COLUMN: "Medicines Simplified" Output Workspace
    # -----------------------------------------------------------------------
    with left_col:
        st.markdown('<h2 class="section-serif">Medicines Simplified</h2>', unsafe_allow_html=True)

        output = st.session_state["last_output"]
        if output is None:
            st.markdown(
                """
                <div class="output-shell">
                    <div class="awaiting-box">
                        <div class="awaiting-title">Awaiting input</div>
                        <div class="awaiting-sub">
                            Upload a discharge PDF, select a clinical sample on the right, or paste your notes and click
                            <strong>Translate &amp; Verify Safety</strong>.
                        </div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            translated = output["translated"]
            audited_meds = output["audited_meds"]
            g_before = output["grade_before"]
            g_after = output["grade_after"]

            green_count = sum(1 for item in audited_meds if item["audit"]["status"] == "GREEN")
            total_meds = len(audited_meds)

            # Readability & Safety Summary Pills
            st.markdown(
                f"""
                <div class="metric-pill-row">
                    <div class="metric-pill">📖 Reading Level: Grade {g_before} → Grade {g_after}</div>
                    <div class="metric-pill">🛡️ Dosage Audit: {green_count}/{total_meds} Verified Matches</div>
                    <div class="metric-pill">🔒 RAM-Only Processing</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            if output.get("simulated_error"):
                st.warning("Demo Safety Test active: First medication dose was altered to 9999 mg to demonstrate Red badge detection.")

            # Section 1: What Happened
            st.markdown("#### 🩺 What Happened")
            st.markdown(
                f'<div class="info-block">{translated.get("simple_summary", "No summary available.")}</div>',
                unsafe_allow_html=True,
            )

            # Section 2: Medications & Safety Badges
            st.markdown("#### 💊 Your Medication Schedule & Dosage Verification")
            if not audited_meds:
                st.info("No active discharge medications were extracted from this note.")
            else:
                for item in audited_meds:
                    med = item["med"]
                    audit = item["audit"]
                    is_green = audit["status"] == "GREEN"
                    card_cls = "med-card" if is_green else "med-card-red"
                    badge_cls = "badge-green" if is_green else "badge-red"
                    badge_text = "🟢 Verified Match" if is_green else "🔴 Check Original Note"

                    st.markdown(
                        f"""
                        <div class="{card_cls}">
                            <div class="med-header">
                                <span class="med-title">{med.get("name", "Medication")} — {med.get("dose", "See instructions")}</span>
                                <span class="{badge_cls}">{badge_text}</span>
                            </div>
                            <div class="med-detail"><strong>How to take:</strong> {med.get("instructions", "Follow label directions.")}</div>
                            <div class="med-detail"><strong>Why it helps:</strong> {med.get("purpose", "Supports your recovery.")}</div>
                            <div class="audit-reason">Auditor check: {audit.get("reason", "")}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

            # Section 3: Warning Signs
            warning_signs = translated.get("warning_signs", [])
            if warning_signs:
                st.markdown("#### 🚨 When to Call a Doctor or Go to the ER")
                bullets = "".join(f"<li>{w}</li>" for w in warning_signs)
                st.markdown(
                    f'<div class="warn-block"><ul style="margin:0; padding-left:1.2rem;">{bullets}</ul></div>',
                    unsafe_allow_html=True,
                )

            # Section 4: Follow-Up
            follow_up = translated.get("follow_up", "")
            if follow_up:
                st.markdown("#### 📅 Next Steps & Follow-Up")
                st.markdown(f'<div class="info-block">{follow_up}</div>', unsafe_allow_html=True)

            # Download Handout + Disclaimer
            handout_txt = build_handout_text(translated, audited_meds, g_before, g_after)
            st.download_button(
                label="⬇️ Download Plain-English Patient Handout (.txt)",
                data=handout_txt,
                file_name="discharge_buddy_recovery_guide.txt",
                mime="text/plain",
                use_container_width=True,
            )
            st.caption("⚠️ Educational comprehension aid only. Always verify medications and dosages with your physician or pharmacist.")


# ===========================================================================
# PAGE 3: EVALUATION & CLINICAL LIMITATIONS
# ===========================================================================
elif st.session_state["nav_page"] == "Evaluation":
    st.markdown('<h2 class="section-serif">Accuracy Report Card &amp; Clinical Boundaries</h2>', unsafe_allow_html=True)

    results = load_results()
    if results is None:
        st.warning(
            "Benchmark file `data/results.json` has not been generated yet. "
            "Run `python evaluate.py` in your terminal to test across all 15 clinical notes and populate this dashboard."
        )
    else:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Clinical Notes Tested", f"{results.get('notes_evaluated', 15)} Cases")
        c2.metric(
            "Avg Reading Grade",
            f"Grade {results.get('avg_grade_after', 0)}",
            delta=f"{round(results.get('avg_grade_after', 0) - results.get('avg_grade_before', 0), 1)} grades easier",
            delta_color="normal",
        )
        c3.metric("Medication Recall", f"{results.get('med_recall_pct', 0)}%")
        c4.metric("Synthetic Error Catch Rate", f"{results.get('error_catch_rate_pct', 0)}%")

        st.markdown("#### 📊 Raw Hospital Note vs. Discharge Buddy Comparison")
        comparison_rows = [
            {
                "Metric": "Flesch-Kincaid Reading Grade",
                "Raw Hospital Discharge Note": f"Grade {results.get('avg_grade_before', 'N/A')} (Clinical Jargon)",
                "Discharge Buddy Output": f"Grade {results.get('avg_grade_after', 'N/A')} (Plain English)",
            },
            {
                "Metric": "Active Medication Extraction Recall",
                "Raw Hospital Discharge Note": "Unstructured narrative & abbreviations",
                "Discharge Buddy Output": f"{results.get('med_recall_pct', 0)}% of expected discharge drugs captured",
            },
            {
                "Metric": "Automated Dosage Verification",
                "Raw Hospital Discharge Note": "No patient-facing safety check",
                "Discharge Buddy Output": f"{results.get('dose_green_pct', 0)}% exact numeric dose match rate",
            },
            {
                "Metric": "Injected Dosage Hallucination Detection",
                "Raw Hospital Discharge Note": "N/A",
                "Discharge Buddy Output": f"{results.get('error_catch_rate_pct', 0)}% caught ({results.get('caught_count', 0)}/{results.get('notes_evaluated', 15)} flagged Red)",
            },
        ]
        st.table(comparison_rows)

    st.markdown("#### ⚠️ Clinical Safety Boundaries & Known Limitations")
    st.markdown(
        """
        <div class="warn-block">
            <strong>Where human clinician or pharmacist review is mandatory:</strong>
            <ul style="margin:0.4rem 0 0 0; padding-left:1.2rem;">
                <li><strong>Scanned or Handwritten PDFs:</strong> Discharge Buddy processes selectable digital text in RAM and does not perform OCR on photographed or handwritten forms.</li>
                <li><strong>Complex Multi-Week Tapering Regimens:</strong> Step-down schedules (such as multi-week steroid tapers) or non-numeric qualitative doses are intentionally flagged <em>Red</em> for direct pharmacist verification.</li>
                <li><strong>Unwritten Verbal Instructions:</strong> Discharge Buddy only audits text present inside the uploaded document and cannot capture verbal bedside guidance from your care team.</li>
            </ul>
        </div>
        """,
        unsafe_allow_html=True,
    )