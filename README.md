# Clinderma Customer Support AI Chatbot

A website support prototype for Clinderma, combining retrieval-augmented generation with customer workflows and human review. The application answers routine questions using client knowledge, maintains conversation context, captures leads, looks up stored orders, and routes unresolved or clinical concerns to authorized staff.

## Features

- Knowledge retrieval using FAISS, with configurable grounding checks and unsupported-answer fallback.
- English, Hindi and Marathi chat paths, conversation history and persistent session state.
- Contact capture, local lead storage, optional Kylas integration and stored order lookup.
- Skin Coach handoff, conversation transcripts, staff takeover and return-to-bot controls.
- Administrator tools for FAQs, documents, draft testing, publication, snapshot restoration and offers.
- Doctor review, audit records, funnel analytics and order/revenue views.
- A website widget that remains hidden on the skin-assessment page.

## Architecture and access

The FastAPI backend serves both the API and the HTML/CSS/JavaScript frontend. There is no separate frontend build step. Language-model, retrieval, CRM and order providers are selected through environment configuration. The implemented generation options include Gemini, Groq and a local grounded fallback. Provider interfaces do not imply that every third-party service is implemented.

Operational records use SQLite locally, with PostgreSQL support through `DATABASE_URL`.

| Role | Access |
| --- | --- |
| Customer | Public website, chat, contact capture, order queries and requests for human support. |
| Administrator | Knowledge publication, offers, conversations, reviews, analytics, audit records and user management. |
| Doctor | Clinical queue, conversations, draft testing and flagged-answer review/correction. |
| Viewer | Permitted read access to records and analytics. |

Staff APIs require authentication and enforce role permissions. Customer sessions do not use a separate account role.

## Local setup

Use a Python virtual environment. The deployment runtime file specifies Python 3.11; install a version supported by the dependencies on your platform.

From the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
```

Create `backend/.env` from `backend/.env.example` if it does not already exist. Configure these settings before starting:

| Setting | Purpose |
| --- | --- |
| `LLM_PROVIDER` | `gemini`, `groq` or `local_grounded`. |
| `LLM_MODEL` | A model available to the selected provider and your account. |
| `GEMINI_API_KEY` | Required for Gemini generation and the Gemini embedding path. |
| `GROQ_API_KEY` | Required when using Groq generation. |
| `EMBEDDING_MODEL` | Embedding model used to build and query the index. |
| `VECTOR_STORE_PROVIDER` | `faiss` or the supported local search path, `local_json`. |
| `CRM_PROVIDER` | `local_db` for local leads; `kylas_api` requires Kylas credentials. |
| `ORDER_PROVIDER` | `clinderma_db` for stored operational orders. |
| `GROUNDING_THRESHOLD` | Retrieval threshold; the code default is `0.60`. |
| `JWT_SECRET` | A stable, private signing secret for staff sessions. |
| `CORS_ORIGINS` | Comma-separated permitted origins; defaults include localhost port 8000. |
| `DATABASE_URL` | Optional PostgreSQL connection URL; otherwise local SQLite is used. |
| `DECISION_GUARDRAIL_ENABLED` | Enables the local clinical review classifier; defaults to `true`. |

Choose compatible model identifiers explicitly. The example environment and deployment manifest contain model/provider settings that must be reviewed before use. Changing embedding models requires rebuilding the corresponding index. Selecting local generation does not by itself eliminate dependencies in the configured retrieval path.

Build the knowledge index when it is missing or the knowledge sources change:

```powershell
python backend/scripts/ingest_kb.py
```

Start the application:

```powershell
python backend/main.py
```

| Page | Local URL |
| --- | --- |
| Website and chat | http://localhost:8000/ |
| Administration | http://localhost:8000/admin |
| Skin Coach dashboard | http://localhost:8000/dashboard.html |
| Skin assessment | http://localhost:8000/assessment.html |
| API documentation | http://localhost:8000/docs |
| Health endpoint | http://localhost:8000/api/health |

The administration page includes development demo sign-in buttons. Replace or disable seeded credentials and remove demo shortcuts before public deployment. Order lookup requires a stored order; authorized administrators can maintain records through `PUT /api/admin/orders/{order_id}`. Kylas synchronization occurs only when the live integration is configured.

## Clinical routing

Deterministic clinical rules run before phone collection, routine intent handling, retrieval and generation. Emergency rule matches retain priority, and explicit requests for human support enter the handoff flow.

A bundled English zero-shot classifier can request moderate clinician review for messages not matched by the rules. It cannot independently declare an emergency or downgrade a rule result. A separate pattern check withholds certain generated prescription instructions and creates a review handoff. These checks reduce specific risks; they do not guarantee clinically correct responses.

The classifier is `MoritzLaurer/xtremedistil-l6-h256-zeroshot-v1.1-all-33`, pinned to revision `c07f66d`, with MIT licensing declared in its bundled model card. Its quantized ONNX file is stored in `backend/models/guardrail/` and is approximately 13 MB. See the [upstream model card](https://huggingface.co/MoritzLaurer/xtremedistil-l6-h256-zeroshot-v1.1-all-33).

Hindi and Marathi use the existing language-specific rules. If the model cannot load, deterministic routing remains active. Set `DECISION_GUARDRAIL_ENABLED=false` for rule-only operation, or `DECISION_MODEL_PATH` to override the local model directory. Routing scores are heuristics, not calibrated clinical probabilities.

The widget prompts after two minutes without customer activity and ends the chat after another 30 seconds without a reply. Ending a conversation does not automatically resolve its clinical ticket.

## Evaluation and limitations

The saved FAQ benchmark evaluates the client's existing live Kandid assistant, not this FastAPI implementation. Its 59 evaluations cover 53 distinct FAQ IDs and report:

| Metric | Mean |
| --- | --- |
| Reference alignment | 67.7% |
| Keyword coverage | 74.2% |
| Key-point coverage | 63.3% |
| Response duration | 10.7 seconds |

Alignment combines literal keyword and key-point coverage. It does not measure clinical accuracy. Repeated questions and uneven batches limit comparisons between customer groups.

The October implementation handoff records 47 passing backend tests. A separate focused guardrail run passed four of five tests: the loaded classifier missed the expected review routing for a painful-red-patch example. These checks do not establish clinical safety, production capacity or a measured improvement over Kandid.

Existing guardrail checks can be run with:

```powershell
python -m unittest discover -s backend/tests -p test_hybrid_guardrail.py -v
```

Production readiness requires clinician-labelled evaluation, privacy and consent review, retention controls, durable storage and load/failure testing. Instagram, WhatsApp and telephone integrations remain future work.

## Repository structure

| Path | Contents |
| --- | --- |
| `backend/app/` | API routes, configuration, authentication, providers and support services. |
| `backend/models/guardrail/` | Bundled local classifier and tokenizer files. |
| `backend/scripts/` | Knowledge-ingestion utilities. |
| `backend/tests/` | Backend regression checks. |
| `frontend/` | Customer site, staff interfaces and chat widget. |
| `Dataset/` | Supplied knowledge sources. |
| `data/` | Retrieval indexes and local operational storage. |
| `WEBSCRAPPER/` | Website extraction and client-assistant evaluation utilities. |
| `reports/` | Evaluation outputs. |

## Deployment

`render.yaml` describes a Render web service. Review its environment settings before deployment: the committed manifest includes older model identifiers and mock CRM/order selections. Configure the intended providers, signing secret, permitted origins and external database explicitly.

Local SQLite records and uploaded files require durable storage when hosted on a service with an ephemeral filesystem. Keep secrets outside version control and restrict access to customer contact details and health-related conversations. Hosting quotas, available models and service terms must be checked for the intended deployment.
