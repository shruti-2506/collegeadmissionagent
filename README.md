
# College Admission Agent — Deployment Guide

## IBM College Admission Advisory Agent (RAG-Based)
**Stack:** Python Flask · IBM watsonx.ai Granite · ChromaDB · Sentence-Transformers

---

## Project Structure

```
College Admission Agent/
├── app.py                          # Flask application & API routes
├── rag_pipeline.py                 # RAG: ingest, retrieve, generate
├── agent_config.py                 # ✏️  AGENT_INSTRUCTIONS (edit here)
├── requirements.txt
├── .env.example                    # Copy to .env and fill credentials
├── .env                            # ⚠️  Never commit to git
│
├── templates/
│   └── index.html                  # Main UI template
├── static/
│   ├── css/style.css
│   ├── js/main.js
│   └── assets/                     # Place logo.png here
│
├── knowledge_base/                 # 📂 Add your institution's documents here
│   ├── admission_policies/         # Admission rules, reservation policy
│   ├── eligibility_criteria/       # Programme-wise eligibility
│   ├── fee_structures/             # Fee circulars, scholarship schemes
│   ├── course_brochures/           # Prospectus, course details
│   ├── deadlines/                  # Academic calendar, key dates
│   └── faqs/                       # Official FAQ documents
│
└── chroma_db/                      # Auto-created ChromaDB vector store
```

---

## Step 1 — IBM Cloud Lite Setup

### 1.1 Create IBM Cloud Account
1. Go to https://cloud.ibm.com/registration
2. Sign up for a **free Lite account** (no credit card required)

### 1.2 Create an API Key
1. IBM Cloud → **Manage** → **Access (IAM)** → **API Keys**
2. Click **Create an IBM Cloud API key** → name it `watsonx-admission-agent`
3. **Download/copy the key** — you cannot see it again

### 1.3 Create a watsonx.ai Project
1. Go to https://dataplatform.cloud.ibm.com
2. Click **New project** → **Create an empty project**
3. Name it `College Admission Agent`
4. Copy the **Project ID** from project settings

### 1.4 Identify your Region URL
| Region        | URL                                        |
|---------------|--------------------------------------------|
| US South      | `https://us-south.ml.cloud.ibm.com`        |
| EU Frankfurt  | `https://eu-de.ml.cloud.ibm.com`           |
| Tokyo         | `https://jp-tok.ml.cloud.ibm.com`          |
| London        | `https://eu-gb.ml.cloud.ibm.com`           |

### 1.5 Lite Plan Limits
- **50,000 Resource Units (RU)/month** free
- `ibm/granite-3-8b-instruct` uses ~0.5–1 RU per 1K tokens
- ~50–100 queries/day on the Lite plan depending on answer length
- The app tracks usage in `usage_log.json` and shows a warning at 85% budget

---

## Step 2 — Local Development Setup

```bash
# 1. Clone / download the project
cd "College Admission Agent"

# 2. Create and activate a virtual environment
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Copy and fill in credentials
cp .env.example .env
# Edit .env with your IBM_API_KEY, IBM_PROJECT_ID, IBM_WATSONX_URL

# 5. Run the app
python app.py
```

Visit: http://localhost:5000

**First launch:** The app will automatically ingest all documents in `knowledge_base/` into ChromaDB. This takes 1–3 minutes on first run. Subsequent starts skip ingestion.

---

## Step 3 — Adding Your Institution's Documents

Replace the sample files in `knowledge_base/` with your actual documents:

| Folder               | What to put here                                          |
|----------------------|-----------------------------------------------------------|
| `admission_policies/`| Official admission brochure, policy PDFs, reservation rules |
| `eligibility_criteria/`| Programme-wise eligibility PDFs/Word docs             |
| `fee_structures/`    | Fee circulars, Shikshan Shulka Samiti approval letters   |
| `course_brochures/`  | Prospectus, department brochures                         |
| `deadlines/`         | Academic calendar, DTE/university notification            |
| `faqs/`              | FAQ sheets, admission helpdesk guides                    |

**Supported formats:** `.txt`, `.pdf`, `.docx`, `.md`

After adding documents, re-ingest:
```bash
# Option 1: Restart the app (auto-ingests if collection is empty)
# Option 2: Force re-ingest via API
curl -X POST http://localhost:5000/api/ingest \
  -H "X-Admin-Key: YOUR_FLASK_SECRET_KEY"
```

---

## Step 4 — Customising the Agent

Open `agent_config.py` — all customisation is in the `AGENT_INSTRUCTIONS` dict:

| Key | What to change |
|-----|---------------|
| `institution_name` | Your college's full name |
| `institution_short` | Abbreviation (e.g., "MIT", "PICT") |
| `tone` | `"formal"` / `"friendly"` / `"professional"` |
| `greeting` | Welcome message in chat |
| `disclaimer` | Legal/verification disclaimer text |
| `model_id` | Switch Granite model (see options in comments) |
| `primary_color` | Brand colour hex code |
| `admission_year` | Current admission year |

---

## Step 5 — Production Deployment

### Option A: Deploy on IBM Code Engine (Free Tier)
```bash
# Build and push Docker image
docker build -t admission-agent .
ibmcloud ce application create \
  --name admission-agent \
  --image your-registry/admission-agent \
  --env-from-secret admission-secrets \
  --port 5000
```

### Option B: Deploy on Railway / Render (Free Tier)
1. Push code to GitHub
2. Connect repository on Railway/Render
3. Set environment variables in dashboard
4. Deploy — auto-detects Python/Flask

### Option C: Gunicorn (Production WSGI)
```bash
gunicorn -w 2 -b 0.0.0.0:5000 --timeout 120 app:app
```

### Environment Variables for Production
```
IBM_API_KEY=<your key>
IBM_PROJECT_ID=<your project id>
IBM_WATSONX_URL=https://us-south.ml.cloud.ibm.com
FLASK_SECRET_KEY=<random 32-char string>
FLASK_ENV=production
FLASK_DEBUG=False
```

---

## Step 6 — API Reference

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Main web UI |
| `/api/chat` | POST | RAG chat query `{"question": "..."}` |
| `/api/courses` | GET | Course list (`?stream=engineering`) |
| `/api/deadlines` | GET | Key dates & deadlines |
| `/api/faqs` | GET | FAQ list |
| `/api/document-checklist` | POST | Generate doc checklist `{"programme":"b.tech","category":"sc"}` |
| `/api/usage` | GET | IBM watsonx.ai RU usage stats |
| `/api/ingest` | POST | Re-ingest knowledge base (requires `X-Admin-Key` header) |

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `IBM API error 401` | Verify `IBM_API_KEY` is correct and active |
| `Project not found` | Check `IBM_PROJECT_ID` in watsonx.ai project settings |
| `No documents found` | Ensure files exist in `knowledge_base/` subdirectories |
| `ChromaDB error` | Delete `chroma_db/` folder and restart to re-ingest |
| `sentence-transformers slow` | Normal on first run — model downloads (~90 MB) |
| `RU budget warning` | Switch to `ibm/granite-3-8b-instruct` (lower RU cost) |

---

## Security Checklist

- [ ] `.env` file is in `.gitignore` — **never commit API keys**
- [ ] Change `FLASK_SECRET_KEY` to a random 32+ character string
- [ ] Set `FLASK_DEBUG=False` in production
- [ ] Restrict `/api/ingest` endpoint with a strong admin key
- [ ] Use HTTPS in production (SSL certificate)

---

*Built with IBM watsonx.ai Granite · ChromaDB · Flask*
*IBM Cloud Lite Plan compatible — No credit card required for development*



