"""
app.py — College Admission Agent (Flask Backend)
RAG pipeline powered by IBM watsonx.ai Granite + ChromaDB
"""

import os
import json
import logging
from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
from dotenv import load_dotenv
from agent_config import AGENT_INSTRUCTIONS as AI

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-key-change-in-prod")
CORS(app)

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
log = logging.getLogger(__name__)

# ─── Lazy-import RAG pipeline (avoids long startup if models not cached) ───────
_pipeline_ready = False

def ensure_pipeline():
    global _pipeline_ready
    if not _pipeline_ready:
        from rag_pipeline import ingest_knowledge_base
        result = ingest_knowledge_base()
        log.info("Knowledge base status: %s", result)
        _pipeline_ready = True


# ─── Routes ───────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template(
        "index.html",
        agent_name=AI["agent_name"],
        institution=AI["institution_name"],
        institution_short=AI["institution_short"],
        tagline=AI["institution_tagline"],
        greeting=AI["greeting"],
        admission_year=AI["admission_year"],
        primary_color=AI["primary_color"],
        accent_color=AI["accent_color"],
        footer_text=AI["footer_text"],
        welcome_banner=AI["welcome_banner"],
    )


@app.route("/api/chat", methods=["POST"])
def chat():
    """Main RAG chat endpoint."""
    data     = request.get_json(force=True)
    question = (data.get("question") or "").strip()

    if not question:
        return jsonify({"error": "Empty question"}), 400

    try:
        ensure_pipeline()
        from rag_pipeline import rag_generate
        result = rag_generate(question)
        return jsonify({
            "answer":      result["answer"],
            "sources":     result["sources"],
            "usage":       result.get("usage"),
            "no_context":  result.get("no_context", False),
        })
    except Exception as exc:
        log.exception("Chat error: %s", exc)
        return jsonify({
            "answer": (
                "I'm experiencing a technical difficulty. "
                f"Please contact {AI['admission_email']} directly."
            ),
            "sources": [],
            "usage": None,
            "no_context": True,
        }), 200  # 200 so frontend doesn't show network error to student


@app.route("/api/courses", methods=["GET"])
def courses():
    """Return structured course data for the Course Explorer panel."""
    stream_filter = request.args.get("stream", "").lower()
    all_courses = [
        {"name": "B.Tech CSE", "stream": "Engineering", "duration": "4 Years",
         "seats": 120, "eligibility": "PCM, ≥45%", "entrance": "MHT-CET / JEE Main",
         "specialisations": ["AI & ML", "Cybersecurity", "Full-Stack", "Data Science"]},
        {"name": "B.Tech AI & Data Science", "stream": "Engineering", "duration": "4 Years",
         "seats": 60, "eligibility": "PCM, ≥45%", "entrance": "MHT-CET / JEE Main",
         "specialisations": []},
        {"name": "B.Tech E&TC", "stream": "Engineering", "duration": "4 Years",
         "seats": 60, "eligibility": "PCM, ≥45%", "entrance": "MHT-CET / JEE Main",
         "specialisations": []},
        {"name": "B.Tech Mechanical", "stream": "Engineering", "duration": "4 Years",
         "seats": 60, "eligibility": "PCM, ≥45%", "entrance": "MHT-CET / JEE Main",
         "specialisations": []},
        {"name": "B.Tech Civil", "stream": "Engineering", "duration": "4 Years",
         "seats": 60, "eligibility": "PCM, ≥45%", "entrance": "MHT-CET / JEE Main",
         "specialisations": []},
        {"name": "MCA", "stream": "Postgraduate", "duration": "2 Years",
         "seats": 60, "eligibility": "B.Sc./BCA/B.Com (with Maths), ≥50%",
         "entrance": "MHT-CET MCA", "specialisations": []},
        {"name": "MBA", "stream": "Postgraduate", "duration": "2 Years",
         "seats": 60, "eligibility": "Any degree ≥50%",
         "entrance": "CAT / MAH-MBA-CET / ATMA",
         "specialisations": ["Finance", "Marketing", "HR", "Analytics", "Operations"]},
        {"name": "M.Tech CSE", "stream": "Postgraduate", "duration": "2 Years",
         "seats": 24, "eligibility": "B.E./B.Tech CSE/IT, ≥50%",
         "entrance": "GATE / GITS-PGT", "specialisations": []},
        {"name": "M.Sc. Data Science", "stream": "Postgraduate", "duration": "2 Years",
         "seats": 30, "eligibility": "B.Sc. CS/Maths/Stats or BCA, ≥50%",
         "entrance": "Direct Merit", "specialisations": []},
        {"name": "BCA", "stream": "Science & Technology", "duration": "3 Years",
         "seats": 60, "eligibility": "Any stream (Maths in 10th), ≥45%",
         "entrance": "Direct Admission", "specialisations": []},
        {"name": "B.Sc. Computer Science", "stream": "Science & Technology", "duration": "3 Years",
         "seats": 60, "eligibility": "Science (Maths), ≥45%",
         "entrance": "Direct Admission", "specialisations": []},
        {"name": "B.Sc. Data Science", "stream": "Science & Technology", "duration": "3 Years",
         "seats": 40, "eligibility": "Any stream with Maths, ≥45%",
         "entrance": "Direct Admission", "specialisations": []},
        {"name": "BBA", "stream": "Management & Commerce", "duration": "3 Years",
         "seats": 60, "eligibility": "Any stream, ≥45%",
         "entrance": "Direct Admission", "specialisations": []},
        {"name": "B.Com", "stream": "Management & Commerce", "duration": "3 Years",
         "seats": 60, "eligibility": "Any stream (Commerce preferred), ≥45%",
         "entrance": "Direct Admission", "specialisations": []},
        {"name": "Diploma in CS", "stream": "Diploma", "duration": "3 Years",
         "seats": 60, "eligibility": "10th SSC, ≥35%",
         "entrance": "Direct Admission", "specialisations": []},
        {"name": "Diploma in ME", "stream": "Diploma", "duration": "3 Years",
         "seats": 60, "eligibility": "10th SSC, ≥35%",
         "entrance": "Direct Admission", "specialisations": []},
    ]
    if stream_filter and stream_filter != "all":
        filtered = [c for c in all_courses if stream_filter in c["stream"].lower()]
        return jsonify(filtered)
    return jsonify(all_courses)


@app.route("/api/deadlines", methods=["GET"])
def deadlines():
    """Return structured deadline data."""
    events = [
        {"event": "MHT-CET 2026 (PCM)",           "date": "2026-04-15", "category": "Entrance Exam",    "programme": "B.Tech"},
        {"event": "MHT-CET 2026 Results",          "date": "2026-06-15", "category": "Results",          "programme": "B.Tech"},
        {"event": "MAH-MBA-CET 2026",              "date": "2026-03-01", "category": "Entrance Exam",    "programme": "MBA"},
        {"event": "GATE 2026 Exam",                "date": "2026-02-01", "category": "Entrance Exam",    "programme": "M.Tech"},
        {"event": "B.Sc./BCA Application Opens",   "date": "2026-05-15", "category": "Application",      "programme": "UG Science"},
        {"event": "B.Sc./BCA Application Closes",  "date": "2026-06-30", "category": "Application",      "programme": "UG Science"},
        {"event": "DTE CAP Registration Opens",    "date": "2026-06-25", "category": "Application",      "programme": "B.Tech"},
        {"event": "DTE CAP Registration Closes",   "date": "2026-07-10", "category": "Application",      "programme": "B.Tech"},
        {"event": "CAP Round 1 Allotment",         "date": "2026-07-20", "category": "Counselling",      "programme": "B.Tech"},
        {"event": "CAP Round 1 Confirmation",      "date": "2026-07-27", "category": "Counselling",      "programme": "B.Tech"},
        {"event": "Mgmt Quota Application Closes", "date": "2026-08-15", "category": "Application",      "programme": "Management Quota"},
        {"event": "Document Submission Deadline",  "date": "2026-08-31", "category": "Documentation",    "programme": "All UG"},
        {"event": "Semester 1 Fees Due",           "date": "2026-07-30", "category": "Fee Payment",      "programme": "All"},
        {"event": "Academic Session Begins",       "date": "2026-09-01", "category": "Academic",         "programme": "B.Tech/PG"},
        {"event": "Semester 2 Fees Due",           "date": "2027-01-10", "category": "Fee Payment",      "programme": "All"},
    ]
    return jsonify(events)


@app.route("/api/faqs", methods=["GET"])
def faqs():
    """Return FAQ list from knowledge base (static for quick-access panel)."""
    faq_list = [
        {"q": "What is the last date to apply for B.Tech?",
         "a": "CAP registration closes 10th July 2026. Management Quota closes 15th August 2026.",
         "source": "GITS Admissions Calendar 2026"},
        {"q": "What documents are required for admission?",
         "a": "10th & 12th marksheets, Leaving Certificate, CET scorecard, Caste/Domicile certificates (if applicable), Aadhaar, 6 passport photos.",
         "source": "Admissions Brochure 2026, Section 4.2"},
        {"q": "What is the application fee for M.Sc. courses?",
         "a": "₹800 for General/OBC; ₹400 for SC/ST/PwD. Non-refundable.",
         "source": "Fee Structure 2026, Section D"},
        {"q": "Which courses can I apply for with a PCM background?",
         "a": "B.Tech CSE, E&TC, ME, CE, AI&DS, B.Sc. CS, B.Sc. Data Science, BCA, BBA, B.Com.",
         "source": "Eligibility Criteria 2026, Section 5"},
        {"q": "Are scholarships available?",
         "a": "Yes — Merit-based (up to 100% waiver), Sports, Girl Child, and Government scholarships available.",
         "source": "Fee Structure 2026, Section F"},
        {"q": "Is hostel available?",
         "a": "Yes — AC (₹65,000/yr) and Non-AC (₹45,000/yr). Mess charges extra (₹42,000/yr).",
         "source": "Admissions Brochure 2026"},
        {"q": "Can Diploma holders apply for B.Tech?",
         "a": "Yes, via lateral entry to 2nd year. Minimum 45% in Diploma required.",
         "source": "Admission Policy 2026, Section 3.4"},
        {"q": "What entrance exams are accepted for MBA?",
         "a": "CAT 2025, MAH-MBA-CET 2026, ATMA, or XAT scores are accepted.",
         "source": "Eligibility Criteria 2026, Section 4"},
    ]
    return jsonify(faq_list)


@app.route("/api/document-checklist", methods=["POST"])
def document_checklist():
    """Generate personalised document checklist based on programme + category."""
    data      = request.get_json(force=True)
    programme = data.get("programme", "").lower()
    category  = data.get("category", "general").lower()

    base_docs = [
        "10th Standard (SSC) Mark Sheet — Original + 2 photocopies",
        "12th Standard (HSC) Mark Sheet — Original + 2 photocopies",
        "School / College Leaving Certificate — Original",
        "Aadhaar Card — Original + photocopy",
        "6 Recent Passport-size Photographs (coloured, white background)",
        "Maharashtra Domicile Certificate — Original + photocopy",
        "Birth Certificate or Age Proof",
        "Medical Fitness Certificate",
    ]
    programme_docs = []
    if "b.tech" in programme or "engineering" in programme:
        programme_docs = [
            "MHT-CET 2026 Score Card — Original",
            "CAP Allotment Letter from DTE Maharashtra",
            "JEE Main 2026 Score Card (if applicable for AIQ seats)",
        ]
    elif "mca" in programme:
        programme_docs = ["MHT-CET MCA 2026 Score Card — Original"]
    elif "mba" in programme:
        programme_docs = ["CAT / MAH-MBA-CET / ATMA / XAT Score Card"]
    elif "m.tech" in programme:
        programme_docs = ["GATE 2026 Score Card — Original", "B.E./B.Tech Degree Certificate + Marksheets"]
    elif "bca" in programme or "b.sc" in programme or "bba" in programme or "b.com" in programme:
        programme_docs = ["12th (HSC) Board Pass Certificate"]

    category_docs = []
    if category in ("sc", "st", "vjnt", "nt"):
        category_docs = [
            "Caste Certificate issued by competent authority — Original + 2 photocopies",
            "Caste Validity Certificate — Original + photocopy",
            "Non-Creamy Layer Certificate (if OBC/NT/VJNT) — issued within last 12 months",
        ]
    elif category == "obc":
        category_docs = [
            "OBC Certificate — Original + 2 photocopies",
            "Non-Creamy Layer Certificate — issued within last 12 months",
        ]
    elif category == "ews":
        category_docs = [
            "EWS Certificate / Income & Asset Certificate — issued by Tehsildar or above",
        ]
    elif category == "nri":
        category_docs = [
            "Valid Passport — Original + photocopy",
            "OCI Card / Visa — Original + photocopy",
            "Foreign Qualification Equivalency Certificate from AIU",
            "Proof of NRI Status of Sponsor",
        ]
    elif category == "management":
        category_docs = ["Management Quota Confirmation Letter from GITS Admissions Office"]
    elif category == "pwd":
        category_docs = [
            "PwD Certificate from competent medical authority — Original",
            "Disability Certificate with percentage of disability",
        ]

    scholarship_docs = []
    if category not in ("nri", "management"):
        scholarship_docs = [
            "Income Certificate (for scholarship / EWS eligibility) — issued by Tehsildar",
        ]

    return jsonify({
        "programme": programme,
        "category":  category,
        "checklist": {
            "base_documents":        base_docs,
            "programme_documents":   programme_docs,
            "category_documents":    category_docs,
            "scholarship_documents": scholarship_docs,
        },
        "note": (
            "This checklist is indicative. Final document requirements will be "
            "confirmed at the time of admission. Contact admissions@gits.edu.in "
            "for programme-specific queries."
        ),
    })


@app.route("/api/usage", methods=["GET"])
def usage_stats():
    """Return current IBM watsonx.ai usage stats."""
    usage_file = os.getenv("USAGE_LOG_FILE", "./usage_log.json")
    if os.path.exists(usage_file):
        with open(usage_file) as f:
            data = json.load(f)
        budget = AI["monthly_ru_budget"]
        pct    = round(data.get("tokens_used", 0) / max(budget, 1) * 100, 1)
        return jsonify({**data, "budget": budget, "used_pct": pct,
                        "warning": pct >= AI["usage_warning_threshold"] * 100})
    return jsonify({"month": "—", "tokens_used": 0, "queries": 0, "budget": AI["monthly_ru_budget"], "used_pct": 0})


@app.route("/api/ingest", methods=["POST"])
def trigger_ingest():
    """Admin endpoint: re-ingest knowledge base."""
    auth = request.headers.get("X-Admin-Key", "")
    if auth != os.getenv("FLASK_SECRET_KEY", ""):
        return jsonify({"error": "Unauthorized"}), 401
    from rag_pipeline import ingest_knowledge_base
    result = ingest_knowledge_base(force=True)
    return jsonify(result)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=os.getenv("FLASK_DEBUG", "True") == "True")
