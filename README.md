# Clinderma Support Chatbot

Clinderma is a web support prototype for a skincare team. Customers can ask questions in English, Hindi or Marathi, check an order, or request a Skin Coach. Staff can pick up a conversation with its transcript, reply directly, and return it to the bot.

[Quick start](#quick-start) · [Try a conversation](#try-a-conversation) · [Configuration](#configuration) · [Tests](#tests) · [Evaluation](#evaluation) · [Deployment](#deployment)

**Run locally without API keys.** FastAPI serves the website, chat widget, staff dashboards and API from one process. The local setup searches the bundled knowledge base and formats a matching answer. No frontend build or index rebuild is required.

## Quick start

Use **Python 3.11** and Git. Run the commands from a fresh checkout. If you already have a `backend/.env` file, keep it and compare it with the [example configuration](backend/.env.example) before starting.

```bash
git clone https://github.com/sumit21012006/Clinderma.git
cd Clinderma
```

**Windows PowerShell**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
if (!(Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }
```

**macOS or Linux**

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
test -f backend/.env || cp backend/.env.example backend/.env
```

**Start the server** from the repository root with the virtual environment active.

```bash
python -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Open [the website](http://127.0.0.1:8000/) and click the chat icon. The [health endpoint](http://127.0.0.1:8000/api/health) should report `healthy`, with `local_grounded` and `local_json` under `providers`. If it reports Gemini or FAISS, check the location of `backend/.env` and any provider variables already set in your shell.

> [!IMPORTANT]
> Use fictional details for demos. The app stores transcripts and contact details in the configured database. The repository tracks `data/clinderma.db`, so review your changes before committing.

## Try a conversation

| Try this | What to look for |
| --- | --- |
| Ask **What is Clinderma?** in the [widget](http://127.0.0.1:8000/). | The local provider returns an answer from the knowledge base. |
| Start a fresh chat and say **I want to talk to a Skin Coach**. | The session appears in the [Skin Coach dashboard](http://127.0.0.1:8000/dashboard) with its transcript. |
| Open **Customer Chats** in [Administration](http://127.0.0.1:8000/admin) as an admin. | Take over a live chat, send a reply, then hand it back to the bot. |
| Visit the [skin assessment](http://127.0.0.1:8000/assessment.html). | The widget stays hidden while the customer completes the form. |

The admin page offers one-click demo sign-in. **Admins** manage users, offers, knowledge entries and chat takeover. **Doctors** review escalations and flagged answers. **Viewers** have read access to selected records and analytics.

To try the API directly, open [Swagger UI](http://127.0.0.1:8000/docs) and send this body to `POST /api/chat`. Reuse the session ID for follow-ups and choose a new one for each independent conversation.

```json
{
  "session_id": "readme-demo-1",
  "message": "What is Clinderma?",
  "language": "en"
}
```

## How a message is handled

```mermaid
flowchart TD
    A[Chat widget] --> B{Staff takeover active?}
    B -->|Yes| C[Staff conversation]
    B -->|No| D{Clinical triage or human request?}
    D -->|Escalate| E[Skin Coach or clinical queue]
    D -->|Continue| F{Request type}
    F -->|Contact, product, offer or order| G[Handle directly]
    F -->|Knowledge question| H[Mask identifiers and search the index]
    H --> I[Check grounding and prepare an answer]
    I -->|Review needed| E
    I -->|Answer ready| J[Reply in the widget]
```

- **Routing.** [Clinical rules](backend/app/services/clinical_triage.py) run before contact collection and retrieval. For unmatched English messages, a [local ONNX classifier](backend/app/services/hybrid_guardrail.py) can request moderate review. Only rules can trigger emergency routing. A separate check withholds certain generated prescription instructions.
- **Privacy.** The [masking service](backend/app/services/pii_masker.py) replaces recognized phone numbers, emails, identifiers and names in outbound model inputs. Pattern matching can miss personal details. Authorized staff can still see original transcripts.
- **Session lifecycle.** After two minutes of inactivity the widget asks whether to continue. Another 30 seconds without a reply ends the chat. Any open clinical ticket remains open.

The bundled English classifier is [xtremedistil-l6-h256-zeroshot-v1.1-all-33](backend/models/guardrail/README.md), revision `c07f66d`. Its model card declares an MIT license. Hindi and Marathi use rule-based routing. Rules also remain active if the classifier fails to load.

## Configuration

Edit `backend/.env` and restart the server. The [example file](backend/.env.example) selects local providers. The [application defaults](backend/app/core/config.py) select Gemini and FAISS if those settings are absent.

| Capability | Local setup | Optional configuration |
| --- | --- | --- |
| Answers | `LLM_PROVIDER=local_grounded` formats retrieved text | Use `gemini` with `GEMINI_API_KEY` and `LLM_MODEL`, or `groq` with `GROQ_API_KEY`. The Groq model is set in the [provider](backend/app/providers/llm_provider.py). |
| Retrieval | `VECTOR_STORE_PROVIDER=local_json` uses RapidFuzz | `faiss` uses Gemini embeddings and requires `GEMINI_API_KEY` even when generation runs locally. |
| Leads | `CRM_PROVIDER=local_db` | `kylas_api` enables Kylas sync with `KYLAS_API_KEY`. |
| Orders | `ORDER_PROVIDER=clinderma_db` reads stored orders | Admins can write records with `PUT /api/admin/orders/{order_id}`. Use `mock_orders` for sample orders. |
| Storage | SQLite at `data/clinderma.db` | Set `DATABASE_URL` for PostgreSQL. |
| Clinical review | `DECISION_GUARDRAIL_ENABLED=true` | Set to `false` for rules only. Override the model directory with `DECISION_MODEL_PATH`. |

### Knowledge base updates

**Push to Live** publishes admin drafts to the database and saves a snapshot for rollback. It does **not** update the chatbot’s search index. The [ingestion script](backend/scripts/ingest_kb.py) reads source documents in [Dataset](Dataset/), blog data and saved Kandid responses. It does not import admin drafts or uploaded documents.

To rebuild the indexes after changing those source files or the embedding model, configure `GEMINI_API_KEY` and `EMBEDDING_MODEL`, then run the following command from the root.

```bash
python backend/scripts/ingest_kb.py
```

This sends source text to Gemini and rewrites the JSON index, FAISS vectors and metadata in [data](data/). Review the inputs first and restart the server after a successful rebuild.

## Tests

Use a disposable checkout with the local example configuration and an empty `DATABASE_URL`. The [integration tests](backend/tests/test_admin_prd.py) write database records and upload a sample document. From the repository root, with the virtual environment active, run the full [backend suite](backend/tests/).

```bash
python -m pip install httpx
cd backend
python -m unittest discover -s tests -v
```

The suite covers authentication, role permissions, knowledge publication, offers, session state, takeover, clinical routing, response formatting and identifier masking.

## Evaluation

The [saved benchmark](WEBSCRAPPER/comparison_results/) measures the **Kandid assistant**. Its 59 responses cover 53 distinct FAQ IDs. These results describe that assistant only.

| Mean alignment | Keyword coverage | Key-point coverage | Response time |
| ---: | ---: | ---: | ---: |
| 67.7% | 74.2% | 63.3% | 10.7 s |

Alignment combines keyword and key-point overlap. Repeated questions and uneven group sizes limit comparisons. Clinical accuracy requires separate clinician review.

[Read the evaluation report](reports/Clinderma_Chatbot_FAQ_Analysis_Report.pdf) · [Recalculate the summary](WEBSCRAPPER/analyze_all_comparisons.py) · [Explore the scraper](WEBSCRAPPER/README.md)

## Deployment

The [Render manifest](render.yaml) starts FastAPI from `backend/`. Its provider choices differ from the local demo. Review the model names, CRM and order settings before deploying.

- Set a private, stable `JWT_SECRET`, restrict `CORS_ORIGINS` to the intended sites, and keep keys outside Git.
- Replace development accounts and remove demo sign-in shortcuts. Review [account seeding](backend/app/core/auth.py) because startup recreates missing demo accounts.
- Use durable storage for operational records and uploads. Keep customer data out of version control and define who can access it and how long it is retained.
- Validate routing with clinician-reviewed conversations and test provider failures before using the prototype with customers.
