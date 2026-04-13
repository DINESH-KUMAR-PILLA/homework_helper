# Cogninest AI — NL2SQL System

> **AI/ML Developer Intern Assignment**  
> Position: AI/ML Developer Intern | Round 1 of 2

A production-quality Natural Language to SQL (NL2SQL) chatbot built with **Vanna AI 2.0** and **FastAPI**.  
Users ask questions in plain English; the system generates SQL, validates it, executes it against a clinic SQLite database, and returns results with optional Plotly charts.

---

## Tech Stack

| Component        | Technology                      | Version   |
|------------------|---------------------------------|-----------|
| Language         | Python                          | 3.10+     |
| NL2SQL Framework | Vanna AI                        | 2.0.x     |
| LLM Provider     | OpenAI (via OpenAILlmService)   | gpt-5     |
| API Framework    | FastAPI                         | 0.110+    |
| ASGI Server      | Uvicorn                         | 0.29+     |
| Database         | SQLite                          | Built-in  |
| Charts           | Plotly                          | 5.20+     |
| Data Processing  | Pandas                          | 2.0+      |

---

## Architecture

```
User
 │
 ▼
POST /chat  ──► InputValidator (Pydantic, max 1000 chars)
                     │
                     ▼
              QueryCache.get()  ──hit──► Return cached response
                     │ miss
                     ▼
              VannaAgent.send_message()
              ┌────────────────────────────────────┐
              │  OpenAILlmService (gpt-5)         │
              │  ToolRegistry                       │
              │    ├─ RunSqlTool                    │
              │    ├─ VisualizeDataTool              │
              │    ├─ SaveQuestionToolArgsTool       │
              │    └─ SearchSavedCorrectToolUsesTool │
              │  DemoAgentMemory (15 seeded Q&A)    │
              │  SqliteRunner ──► clinic.db          │
              └────────────────────────────────────┘
                     │
                     ▼
              SQLValidator (SELECT-only, regex + blocklist)
                     │
                     ▼
              ChartGenerator (Plotly — bar / line / pie)
                     │
                     ▼
              QueryCache.set()
                     │
                     ▼
              ChatResponse { message, sql_query, columns,
                             rows, row_count, chart, chart_type,
                             cached, response_time_ms }
```

---

## Prerequisites

- Python **3.10** or newer
- An **OpenAI API key** — get one at [platform.openai.com/account/api-keys](https://platform.openai.com/account/api-keys)
- `pip` (comes with Python)

---

## Setup

### 1. Clone / download the project

```bash
git clone <your-repo-url>
cd <project-folder>
```

### 2. Create a virtual environment (recommended)

```bash
python -m venv venv
source venv/bin/activate       # macOS / Linux
# venv\Scripts\activate        # Windows
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
```

Open `.env` and set your OpenAI API key:

```env
OPENAI_API_KEY=your-actual-key-here
DATABASE_PATH=clinic.db
LOG_LEVEL=INFO
CACHE_TTL_SECONDS=300
OPENAI_MODEL=gpt-5
```

### 5. Create the database

```bash
python setup_database.py
```

Expected output:
```
  Schema created.
  Inserting doctors …
  Inserting patients …
  Inserting appointments …
  Inserting treatments …
  Inserting invoices …

✅ Created 200 patients, 15 doctors, 500 appointments, 350 treatments, 300 invoices.
   Database saved to: /path/to/clinic.db
```

### 6. Seed agent memory

```bash
python seed_memory.py
```

Expected output:
```
✅ Seeded 17/17 Q&A pairs into DemoAgentMemory.
```

### 7. Start the API server

```bash
uvicorn main:app --port 8000 --reload
```

The API is now live at **http://localhost:8000**  
Interactive docs (Swagger UI): **http://localhost:8000/docs**

---

## API Reference

### `POST /chat`

Ask a natural language question about the clinic data.

**Request**
```json
{
  "question": "Who are the top 5 patients by total spending?"
}
```

**Response**
```json
{
  "message": "Here are the top 5 patients by total spending...",
  "sql_query": "SELECT p.first_name || ' ' || p.last_name AS patient_name, ROUND(SUM(i.total_amount), 2) AS total_spending FROM invoices i JOIN patients p ON p.id = i.patient_id GROUP BY i.patient_id ORDER BY total_spending DESC LIMIT 5",
  "columns": ["patient_name", "total_spending"],
  "rows": [["Aarav Sharma", 4820.50], ["Priya Patel", 4210.00]],
  "row_count": 5,
  "chart": { "data": [...], "layout": {...} },
  "chart_type": "bar",
  "cached": false,
  "response_time_ms": 1432.5
}
```

**cURL example**
```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"question": "How many patients do we have?"}'
```

---

### `GET /health`

Check service liveness and database connectivity.

**Response**
```json
{
  "status": "ok",
  "database": "connected",
  "agent_memory_items": 17,
  "cache_size": 3
}
```

**cURL example**
```bash
curl http://localhost:8000/health
```

---

## Sample Questions

| Category     | Example Question                                          |
|--------------|-----------------------------------------------------------|
| Patients     | How many patients do we have?                             |
| Patients     | Which city has the most patients?                         |
| Doctors      | Which doctor has the most appointments?                   |
| Appointments | Show monthly appointment count for the past 6 months      |
| Appointments | What percentage of appointments are no-shows?             |
| Financial    | What is the total revenue?                                |
| Financial    | Show all unpaid invoices                                  |
| Financial    | Average treatment cost by specialization                  |
| Time-based   | Show revenue trend by month                               |
| Mixed        | List patients who have visited more than 3 times          |

---

## Environment Variables

| Variable            | Default          | Description                                 |
|---------------------|------------------|---------------------------------------------|
| `OPENAI_API_KEY`    | *(required)*     | OpenAI API key                              |
| `DATABASE_PATH`     | `clinic.db`      | Path to SQLite database                     |
| `LOG_LEVEL`         | `INFO`           | Logging verbosity: DEBUG / INFO / WARNING   |
| `CACHE_TTL_SECONDS` | `300`            | Seconds before a cached result expires      |
| `OPENAI_MODEL`      | `gpt-5`          | OpenAI model to use                          |

---

## Project Structure

```
.
├── setup_database.py   # Creates clinic.db + realistic dummy data
├── vanna_setup.py      # Vanna 2.0 Agent wiring (singleton)
├── seed_memory.py      # Seeds 17 Q&A pairs into DemoAgentMemory
├── sql_validator.py    # SELECT-only SQL safety module
├── cache.py            # TTL in-memory query cache
├── main.py             # FastAPI application (POST /chat, GET /health)
├── requirements.txt    # Python dependencies
├── .env.example        # Environment variable template
├── README.md           # This file
├── RESULTS.md          # 20-question test results
└── clinic.db           # Generated SQLite database (git-ignored)
```

---

## Design Decisions

### Why Vanna 2.0?
Vanna 2.0 introduces a proper Agent-based architecture (Agent + ToolRegistry + DemoAgentMemory) which replaces the monolithic VannaBase + ChromaDB pattern from 0.x. This separation of concerns makes the system more maintainable and extensible.

### Why OpenAI?
OpenAI models have broad availability and a stable API surface, and the Vanna OpenAI integration works well for structured SQL generation with production-ready tooling.

### Why a custom SQL validator?
Even though Vanna's SqliteRunner only executes SQL, the LLM could theoretically generate destructive queries. A dedicated validator (regex + blocklist) adds an explicit, auditable safety layer that is independent of the LLM provider.

### Why an in-memory cache?
Clinic dashboards often ask the same aggregated questions repeatedly. A 5-minute TTL cache eliminates redundant OpenAI API calls and makes repeated queries near-instant.

### Agent singleton
The Vanna Agent is expensive to construct (LLM client setup, tool registration). Using `functools.lru_cache(maxsize=1)` ensures it is built exactly once per process.

---

## Limitations

1. **In-memory agent memory** — DemoAgentMemory is reset when the server restarts. A production system would persist memory to disk or a vector database.
2. **No authentication** — The API is open. Add OAuth2/JWT before any public deployment.
3. **SQLite only** — The SqliteRunner is configured for clinic.db. Adapting to PostgreSQL requires switching to a different runner.
4. **Single-process cache** — The in-memory cache is not shared across multiple uvicorn workers. Use Redis for multi-worker deployments.
5. **OpenAI rate limits** — OpenAI usage is subject to quota and rate limits. Heavy use may trigger 429 errors.

---

## Running the full pipeline

```bash
pip install -r requirements.txt
python setup_database.py
python seed_memory.py
uvicorn main:app --port 8000
```

---

*Submitted by: [Your Name] | Cogninest AI Intern Assignment | April 2026*
# homework_helperr
