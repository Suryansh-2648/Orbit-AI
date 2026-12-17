# Orbit

> **"One core. Many agents. Orbit routes every request to the specialist best suited to handle it."**

Orbit is a full-stack, multi-agent personal super-assistant platform. A central LLM-powered **Core Router** inspects every user request, classifies intent, persists memory in **PostgreSQL**, and delegates execution to one of three specialist satellites orbiting around it—paired with a **React + Vite + Tailwind + React Bits** UI that reflects live orbital routing telemetry.

---

## Architecture

```
+-----------------------------------------------------------------------------+
|                        React + Vite + React Bits UI                         |
|   /login  |  /signup  |  /dashboard (OrbitVisual + ChatBox + HistoryPanel)  |
+--------------------------------------+--------------------------------------+
                                       | Axios + JWT (Authorization: Bearer)
                                       v
+-----------------------------------------------------------------------------+
|                         FastAPI Backend (main.py)                           |
|   POST /signup   POST /login   POST /chat   GET /history   GET /exports/*   |
+--------------------------------------+--------------------------------------+
                                       |
                                       v
+-----------------------------------------------------------------------------+
|                          Core Router (core_router.py)                       |
|    Groq LLM (llama-3.3-70b-versatile) -> {"agent": "...", "reason": "..."}  |
+------------------+-------------------+-------------------+------------------+
                   |                   |                   |
      +------------+----+    +---------+--------+    +-----+------------+
      |  Knowledge Sat  |    |   Research Sat   |    |     Task Sat     |
      |  (RAG / Chroma) |    | (Plan-Act-Obsv.) |    | (Notes & Export) |
      +--------+--------+    +---------+--------+    +--------+---------+
               |                       |                      |
               v                       v                      v
        ChromaDB +              DuckDuckGo Search       /exports/*.pdf
   all-MiniLM-L6-v2          + BeautifulSoup4 Scrape    /exports/*.md
   (/knowledge_docs)
               |                       |                      |
               +-----------------------+----------------------+
                                       |
                                       v
+-----------------------------------------------------------------------------+
|                       PostgreSQL (SQLAlchemy ORM)                           |
|        users   |   conversations   |   documents   |   agent_steps          |
+-----------------------------------------------------------------------------+
```

### Specialist Satellites

1. **Knowledge Satellite (`backend/satellite_knowledge.py`)**
   - Indexes `.txt` and `.md` files from `knowledge_docs/` on startup into PostgreSQL (`documents`) and local **ChromaDB** using `sentence-transformers` (`all-MiniLM-L6-v2`) with ~500-token chunks and ~50-token overlap.
   - Retrieves the top-4 chunks per query and generates a grounded answer with inline source citations (or a clear message if no knowledge base is loaded).

2. **Research Satellite (`backend/satellite_research.py`)**
   - Executes a structured agentic loop:
     - **PLAN**: Generates 3–5 search sub-questions.
     - **ACT**: Queries DuckDuckGo (`duckduckgo-search`) and scrapes top 2–3 URLs per sub-question via `requests` + `BeautifulSoup4`.
     - **OBSERVE**: Summarizes collected evidence and retries up to 2 times if coverage is insufficient.
     - **SYNTHESIZE**: Produces a structured report (`Introduction`, `Findings`, `Conclusion`, `Sources`).
   - Logs every phase (`PLAN`, `ACT`, `OBSERVE`, `SYNTHESIZE`) into PostgreSQL `agent_steps`.

3. **Task Satellite (`backend/satellite_task.py`)**
   - **Summarize & Export**: Summarizes recent conversation history via Groq, exports both `.md` and `.pdf` (`markdown2` + `fpdf2`) into `backend/exports/`, and returns downloadable `/exports/{filename}` links.
   - **Notes & Reminders**: Saves personal notes and reminders as tagged entries (`tag="note"` or `tag="reminder"`) in `conversations`.

---

## Project Structure

```text
Orbit/
├── docker-compose.yml              # PostgreSQL 16 service
├── README.md
├── knowledge_docs/                 # Seed academic & study documents for RAG
│   ├── academic_writing_guide.txt
│   ├── computer_science_fundamentals.txt
│   └── study_strategies_and_exam_prep.txt
├── backend/
│   ├── .env.example
│   ├── requirements.txt
│   ├── database.py                 # SQLAlchemy models: users, conversations, documents, agent_steps
│   ├── auth.py                     # JWT (python-jose) + bcrypt (passlib) auth
│   ├── llm_client.py               # Groq SDK client (llama-3.3-70b-versatile)
│   ├── core_router.py              # Central intent classifier & satellite dispatcher
│   ├── satellite_knowledge.py      # ChromaDB + all-MiniLM-L6-v2 RAG specialist
│   ├── satellite_research.py       # PLAN -> ACT -> OBSERVE -> SYNTHESIZE web agent
│   ├── satellite_task.py           # Notes/reminders & Markdown/PDF export specialist
│   └── main.py                     # FastAPI server & API routes
└── frontend/
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── api/client.js           # Axios instance with JWT Authorization interceptor
        ├── components/
        │   ├── reactbits/          # Aurora, Orb, SpotlightCard, StarBorder, BlurText, ShinyText, Magnet, AnimatedContent
        │   ├── AuthLayout.jsx
        │   ├── OrbitVisual.jsx     # Live Core + 3 Satellites orbital diagram
        │   ├── ChatBox.jsx
        │   ├── MessageBubble.jsx
        │   └── HistoryPanel.jsx
        └── pages/
            ├── Login.jsx
            ├── Signup.jsx
            └── Dashboard.jsx
```

---

## Setup & Running Locally

### 1. Start PostgreSQL (Docker)

From the project root (`Orbit/`):

```bash
docker-compose up -d
```

Verify Postgres is healthy:

```bash
docker-compose ps
```

### 2. Backend Setup (Python 3.11+, FastAPI, Uvicorn)

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment:

- **Windows (PowerShell):** `.\.venv\Scripts\Activate.ps1`
- **macOS / Linux:** `source .venv/bin/activate`

Install dependencies and configure `.env`:

```bash
pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env` and set your **Groq API key**:

```env
GROQ_API_KEY=gsk_your_actual_groq_api_key
```

Start the FastAPI server:

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

On startup, FastAPI automatically:
- Creates PostgreSQL tables (`users`, `conversations`, `documents`, `agent_steps`)
- Indexes all `.txt` files in `knowledge_docs/` into ChromaDB (`backend/chroma_db/`) and `documents`

API docs are available at `http://localhost:8000/docs`.

### 3. Frontend Setup (React + Vite + Tailwind + React Bits)

In a new terminal from the project root:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser, create an account on `/signup`, and start chatting!

---

## Example Prompts to Demo Each Satellite

- **Knowledge Satellite (RAG):**
  - *"What is the IMRaD structure and how does the PEEL paragraph method work?"*
  - *"Explain Big-O complexity classes and the Coffman deadlock conditions."*
- **Research Satellite (Plan → Act → Observe → Synthesize):**
  - *"Research the latest advancements in solid-state battery technology."*
  - *"Compare FastAPI and Litestar for Python microservices."*
- **Task Satellite (Notes, Reminders & PDF Export):**
  - *"Save a note: Review spaced repetition schedule before Friday midterm."*
  - *"Summarize our conversation and export a PDF report."*
