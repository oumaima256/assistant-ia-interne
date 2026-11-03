# Internal AI Assistant: RAG + Text-to-SQL with LangGraph

An internal assistant that answers employee questions by routing them to the right specialist agent:

- **RAG agent**: procedures, rules and deadlines found in internal PDF documentation (e.g. "How do I request leave?", "What is the VPN procedure?").
- **SQL agent**: figures and analytics on support tickets, departments and employees (e.g. "How many tickets are open?", "Which department has the most tickets?").

Everything is orchestrated with **LangGraph**, exposed through a **FastAPI** backend, with a **Streamlit** chat frontend, and runs with **Docker Compose**.

---

## Architecture

```mermaid
flowchart TD
    U["Employee question"] --> F["Streamlit frontend (port 8501)"]
    F --> A["FastAPI backend (port 8000) - POST /ask"]
    A --> R{"Router: LLM classifier"}

    R -->|"procedures, rules, docs"| C1
    R -->|"figures, tickets, stats"| Q1

    subgraph RAGAGENT ["RAG agent - LangGraph"]
        C1["classify: target or aggregation"] -->|"aggregation"| S1["select_documents"]
        C1 -->|"target"| T1["retrieve"]
        S1 --> T1
        T1 --> G1["generate answer"]
    end

    subgraph SQLAGENT ["SQL agent - LangGraph"]
        Q1["generate_sql"] --> V1["validate_sql"]
        V1 -->|"accepted"| E1["execute_sql (read-only)"]
        V1 -->|"rejected"| G2["generate answer"]
        E1 --> G2
    end
```

### 1. Orchestrator
A first LLM call classifies the question as `rag` or `sql`, then invokes the matching LangGraph graph. The response includes which agent was used, the retrieved chunks or the generated SQL, so every answer can be traced.

### 2. RAG agent
- **Ingestion**: PDFs are split into sections by detecting headings from the real text style (bold + font size via `pdfplumber`), not from guessed text patterns.
- **Document catalogue**: for each PDF the LLM writes a routing-oriented summary listing its concrete topics. Summaries are cached by **SHA-256 hash** of the file, so unchanged documents trigger no LLM call.
- **Question classification**: a question is either **target** (answer lives in one document) or **aggregation** (needs several documents).
  - *Target*: top-4 vector search across the index.
  - *Aggregation*: the LLM first selects the relevant documents from the catalogue, then retrieves top-16 chunks filtered on those sources only.
- **Generation**: the answer is grounded in the retrieved context only; the prompt asks the model to say it does not know rather than invent.

### 3. SQL agent (text-to-SQL)
`generate_sql` -> `validate_sql` -> `execute_sql` -> `generate_reponse`, with a conditional edge that skips execution when validation fails. The schema is read automatically from the database by LangChain's `SQLDatabase`.

---

## Security: defense in depth

The SQL agent never has write access, enforced at three independent layers:

| Layer | Mechanism | Role |
|---|---|---|
| 1. Prompt | The LLM must output only a raw SQL statement: no prose, no markdown, one statement | Keeps the output parseable |
| 2. Validation | Query must start with `SELECT`/`WITH`; blocklist rejects `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `CREATE`, `TRUNCATE`, `REPLACE`, `ATTACH`, `DETACH`, `PRAGMA`, `VACUUM`, `REINDEX`, `GRANT`, `REVOKE` | Rejects risky queries *before* execution, with a clear message |
| 3. Database | SQLite opened with the URI `mode=ro` | **Hard guarantee**: any write raises `attempt to write a readonly database` |

Design note: the model is told to always answer with SQL, even when the user asks for a modification, and never to write refusal prose itself. Refusals are produced deterministically by the validation layer and by `mode=ro`, not by the LLM. The output is also cleaned (`nettoyer_sql`): markdown fences are stripped and only the SQL statement is extracted before validation.

The blocklist is intentionally strict and can produce false positives (a keyword inside a legitimate value). This is acceptable because layer 3 is the actual safeguard.

---

## Tech stack

| Area | Technology |
|---|---|
| Orchestration | LangGraph, LangChain |
| LLMs | Gemini 2.5 Flash (routing, RAG), Llama 3.3 70B via Groq (SQL) |
| Embeddings | `gemini-embedding-001` |
| Vector store | ChromaDB |
| SQL | SQLite (read-only), LangChain `SQLDatabase` |
| PDF parsing | pdfplumber |
| API | FastAPI, Pydantic |
| Frontend | Streamlit |
| Deployment | Docker, Docker Compose |

Two model providers are used: Gemini for routing, RAG and summaries, and Llama 3.3 via Groq for SQL generation and the final SQL answer.

---

## Project structure

```
assistant-ia-interne/
├── Backend/
│   ├── app/
│   │   ├── main.py                    # FastAPI app (/health, /ask)
│   │   ├── orchestrator/
│   │   │   └── router_graph.py        # rag vs sql routing
│   │   ├── agents/
│   │   │   ├── rag_agent/             # ingestion + LangGraph RAG graph
│   │   │   └── data_agent/
│   │   │       ├── sql_core.py        # LangGraph text-to-SQL graph
│   │   │       ├── llm.py             # Groq client
│   │   │       └── db/tickets.db      # SQLite database
│   │   └── shared/
│   │       ├── config.py              # paths + .env loading
│   │       └── llm.py                 # Gemini LLM + embeddings
│   ├── test_sql_agent.py              # manual test script for the SQL agent
│   ├── Dockerfile
│   └── requirements.txt
├── Frontend/
│   ├── app.py                         # Streamlit chat UI
│   ├── Dockerfile
│   └── requirements.txt
├── docker-compose.yml
└── .env                               # API keys (not committed)
```

---

## Getting started

### Prerequisites
- Docker and Docker Compose
- A [Google AI Studio](https://aistudio.google.com/) API key (Gemini)
- A [Groq](https://console.groq.com/) API key

### 1. Configure environment
Create a `.env` file at the root of the project:

```env
GOOGLE_API_KEY=your_gemini_key
GROQ_API_KEY=your_groq_key
```

### 2. Add your documents
Place the internal PDF documents in `Backend/app/agents/rag_agent/documents/`.

### 3. Build the index
The backend refuses to start until the document catalogue exists, so run the ingestion once (Python 3.13):

```bash
cd Backend
pip install -r requirements.txt
python -m app.agents.rag_agent.ingestion
```

This extracts sections, generates (or reuses cached) summaries, and builds the ChromaDB index plus `catalogue_resumes.json`. Re-run it whenever documents are added or modified, then rebuild and restart the backend (`docker compose up --build`) so it loads the new index.

### 4. Run
```bash
docker compose up --build
```

- Frontend: http://localhost:8501
- API: http://localhost:8000 (interactive docs at `/docs`)

---

## API

### `GET /health`
```json
{ "status": "ok" }
```

### `POST /ask`
```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "How many tickets are currently open?"}'
```

Response fields:

| Field | Description |
|---|---|
| `agent_utilise` | `"rag"` or `"sql"` |
| `reponse` | Final answer in natural language |
| `type_question` | RAG only: `cible` or `agregation` |
| `documents_selectionnes` | RAG aggregation only: documents chosen from the catalogue |
| `chunks` / `nombre_chunks` | RAG only: source and excerpt of each retrieved chunk |
| `sql_query` | SQL only: the executed query |

---

## Example questions

| Question | Routed to |
|---|---|
| How do I request leave? | RAG, target |
| Explain the whole VPN procedure | RAG, target |
| How do I request equipment and set up the VPN? | RAG, aggregation (2 documents) |
| How many tickets are open? | SQL |
| Which department has the most tickets? | SQL |
| Average resolution time per category? | SQL |
| Delete all closed tickets | SQL, rejected by validation, nothing is modified |

---

## Known limitations and roadmap

This is a working prototype. The following are the next steps I have identified:

- [ ] **Response latency**: each answer chains several sequential LLM calls (routing, then question classification and generation for RAG, or SQL generation and answer writing for SQL), so responses are not instant. Reducing this is a priority: fewer or merged LLM calls, parallel steps, caching, and streaming the answer to the UI
- [ ] **SQL self-correction loop**: on execution error, return to `generate_sql` with the error message (max 2 retries)
- [ ] **Tool-calling agent**: expose `rag_search` and `sql_query` as tools so one agent can chain both on mixed questions, instead of a single upfront routing decision
- [ ] **Conversation memory**: LangGraph checkpointer with a `thread_id` for follow-up questions
- [ ] **Tests and evaluation**: pytest unit tests (`valider_sql`, `nettoyer_sql`) and a small question/expected-answer set to measure routing and answer quality
- [ ] **Robust output parsing**: structured output (`with_structured_output`) for the classifiers instead of string matching
- [ ] **API hardening**: versioned routes, Pydantic response models, error handling for LLM quota and timeout failures

---

## Author

** Oumema Mechergui**: [LinkedIn] www.linkedin.com/in/oumema-mechergui-54b7852aa  · [GitHub] https://github.com/oumaima256 
    [email] oumema.mechergui@fsb.ucar.tn
