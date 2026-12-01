<<<<<<< HEAD
# SPSD Query Resolution Bot

AI support bot that answers user questions by retrieving similar historical queries from ChromaDB and rephrasing the matched resolution with your locally hosted LLM.

## Features

- FastAPI backend with modular OOP services
- React frontend with bottom-left chat widget
- Changeable background (gradients, image URL, solid color)
- ChromaDB vector search with configurable similarity threshold
- Refuses to answer when no good historical match is found
- Ollama embeddings using `granite-embedding:278m`
- CSV ingest APIs for updating the vector database anytime
- Docker Compose setup for backend, frontend, and ChromaDB

## Human-approved agent workflow

The chat workflow returns one bounded next action: `answer`, `clarify`, or `offer_incident`. The assistant may recommend escalation, but it does not submit an incident. When an incident is offered, the user's original question is copied into the issue summary and description fields. The user supplies the remaining incident details, reviews the completed form, and explicitly confirms before the backend sends it to BMC.

The admin view includes **Agent workflow observability**: 30-day action and escalation counts, an incident funnel, and the latest 100 workflow events. Events record action selection, user decisions, and server-reported BMC submission outcomes. They do not store chat content, incident form values, credentials, or model reasoning. The dashboard endpoint is admin-only; event ingestion is restricted to the current authenticated session and its workflow ID.

### Architecture

```mermaid
flowchart LR
    User[User] --> UI[React chat UI]
    UI --> API[FastAPI chat workflow]
    API --> RAG[RAG retrieval + action selection]
    RAG <--> Chroma[(ChromaDB)]
    RAG <--> LLM[LLM provider]
    API --> Decision{Next action}
    Decision -->|answer / clarify / offer_incident| UI
    UI -->|original question prefilled; user enters remaining details| Form[Incident form and review]
    Form -->|explicit user confirmation| BMCAPI[FastAPI BMC proxy]
    BMCAPI --> BMC[BMC]
    BMC -->|incident ID or error| UI
    API -->|Selected action and duration| Events[(Workflow events)]
    UI -->|Human decisions| EventAPI[Authenticated event API]
    EventAPI --> Events
    Admin[Admin dashboard] -->|Admin-only metrics API| Events
```

### Conversation and incident flow

```mermaid
flowchart TD
    Start[User asks support question] --> Retrieve[Retrieve relevant resolution]
    Retrieve --> Choose{Choose next action}
    Choose -->|answer| Respond[Return answer]
    Choose -->|clarify| Ask[Ask for clarification]
    Choose -->|offer_incident| Offer[Ask whether user wants an incident]
    Offer --> Accept{User accepts?}
    Accept -->|No| End[End escalation]
    Accept -->|Yes| Prefill[Prefill issue summary and description from user question]
    Prefill --> Enter[User enters remaining incident details]
    Enter --> Review[Show details for review]
    Review -->|Edit| Enter
    Review -->|Cancel| End
    Review -->|Confirm and submit| Submit[Backend validates and submits to BMC]
    Submit --> Result[Show incident ID or submission error]
```

## Project structure

```
SPSD_Bot/
├── backend/          # FastAPI app, services, scripts
├── frontend/         # React + Vite UI
├── docker-compose.yml
└── .env.example
```

## Prerequisites

- Python 3.11+
- Node.js 20+
- Docker (optional, for containerized run)
- Access to your local LLM gateway

## Configuration

Copy the example environment file and update values:

```powershell
Copy-Item .env.example .env
```

Important settings:

- `LLM_BASE_URL` — your local MLflow/OpenAI-compatible gateway
- `LLM_MODEL` — endpoint/model name
- `SIMILARITY_THRESHOLD` — minimum match score before answering
- `OLLAMA_BASE_URL` — Ollama server URL (default `http://localhost:11434`)
- `EMBEDDING_MODEL_NAME` — Ollama embedding model (default `granite-embedding:278m`)
- `EMBEDDING_BATCH_SIZE` — number of CSV rows sent per embedding request (default `128`)
- `AGENT_OBSERVABILITY_ENABLED` — set to `true` to show the Agent workflow observability section in the admin view (default `false`)
- `BMC_MOCK_MODE` — set to `true` to mock BMC incident authentication and creation locally (default `false`)

For local incident-flow testing without a reachable BMC service, configure the two mock accounts and enable the mock before starting the backend:

```cmd
set "BMC_MOCK_MODE=true"
set "BMC_MOCK_USERNAME_1=your-first-test-username"
set "BMC_MOCK_PASSWORD_1=your-first-test-password"
set "BMC_MOCK_USERNAME_2=your-second-test-username"
set "BMC_MOCK_PASSWORD_2=your-second-test-password"
scripts\start-backend.cmd
```

In mock mode, only the configured username/password pairs are accepted. Incident submissions return a generated ID in the `INC00000` + seven digits format without contacting BMC. Disable mock mode with `set "BMC_MOCK_MODE=false"` before starting the backend when using the real service. Do not enable mock mode in production. The `?incidentPreview=1` query parameter is only a UI preview; it disables submission and does not switch the API to a mock.

## Quick start (Windows PowerShell)

### 1. Create the Python environment and install backend dependencies

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Install and start Ollama, then ensure the configured embedding model is available:

```powershell
ollama pull granite-embedding:278m
```

### 2. Start ChromaDB

Option A: run ChromaDB with Docker

```powershell
docker run -d --name spsd-chroma -p 8000:8000 chromadb/chroma:latest
```

Option B: run ChromaDB without Docker

```powershell
pip install chromadb
chroma run --host 0.0.0.0 --port 8000 --path .\chroma
```

Option C: use Docker Compose

```powershell
docker compose up -d chroma
```

### 3. Start the backend

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
$env:CHROMA_HOST="localhost"
$env:CHROMA_PORT="8000"
$env:CSV_PATH="./data/BMC_Last_4months_data_along_with_faq.csv"
$env:LLM_MODEL="ollama-llama31-8b"
$env:OLLAMA_BASE_URL="http://localhost:11434"
$env:EMBEDDING_MODEL_NAME="granite-embedding:278m"
uvicorn app.main:app --reload --port 8001
```

The backend API will be available at `http://localhost:8001`.

### 4. Ingest your data into ChromaDB

Option A: ingest through the API

```powershell
curl -X POST http://localhost:8001/api/ingest/rebuild
```

Option B: ingest directly with the provided script

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python scripts/ingest_data.py csv .\data\BMC_Last_4months_data_along_with_faq.csv
```

The default `CSV_PATH` points to `data/BMC_Last_4months_data_along_with_faq.csv`.
Ingestion clears the configured collection, embeds valid rows in batches, and logs
source, skipped, stored, and final Chroma document counts. Both ingestion and chat
use the same Ollama embedding model.

### 5. Start the frontend

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

## Transfer to an offline Windows PC

The Python wheels and npm packages must be prepared for the target machine's
Python version and CPU architecture. On an internet-connected Windows machine,
run this from the repository root (the default targets Python 3.11 x64):

```powershell
.\scripts\prepare-offline-bundle.ps1 -PythonVersion 3.11 -Platform win_amd64
```

Copy the resulting `offline-bundle` folder and the project folder to the
restricted PC. The restricted PC still needs Python, Node.js, and (if using
Docker) Docker Desktop installed; these installers are not Python wheels.
Then run:

```powershell
.\scripts\install-offline-bundle.ps1 -BundlePath .\offline-bundle -ProjectPath .\SPSD_Bot
```

If PowerShell is unavailable, open `cmd.exe`, go to the project folder, and
run the Command Prompt version instead:

```bat
scripts\install-offline-bundle.cmd D:\offline-bundle C:\Apps\SPSD_Bot
```

The second path is optional when `cmd.exe` is already inside the project
folder. The installer uses `pip --no-index` and `npm --offline`, so it does
not contact the internet.

This installs the backend entirely from local wheels and the frontend entirely
from the local npm cache. The bundle includes CPU PyTorch and all transitive
Python dependencies. Do not reuse a `win_amd64` bundle on Linux, ARM, or a
different Python minor version; create another bundle with matching parameters.

The embedding model is already stored under `backend/models`, so runtime model
download is not required. ChromaDB and PostgreSQL are separate services. If
the target PC cannot pull Docker images, export them on the connected machine
with `docker save` and import them there with `docker load`, or install/run
those services separately.

## Start services without PowerShell

The target PC must have Python and Node.js installed and available through
`PATH`. These are runtimes, not project packages; transfer their installers
or approved offline installers separately if the target PC does not have them.

Open three separate `cmd.exe` windows from the project folder and run these
commands in this order:

```bat
scripts\start-chroma.cmd
```

```bat
scripts\start-backend.cmd
```

```bat
scripts\start-frontend.cmd
```

Then open `http://localhost:5173`. The backend API is at
`http://localhost:8001`, and ChromaDB is at `http://localhost:8000`.

To access the frontend from another PC on the same network, open
`http://<host-PC-LAN-IP>:5173` (for example, `http://10.161.11.141:5173`).
If it is not reachable, allow Node.js/Vite through Windows Defender Firewall
on the host PC's Private network, or allow inbound TCP traffic on port 5173.
Both PCs must be on a network that permits device-to-device connections.

The ChromaDB launcher uses the local `backend\chroma` directory. If you want
to start with an empty vector database, stop ChromaDB, move that directory
aside, start ChromaDB again, and rebuild the vectors from the backend API:

```bat
curl -X POST http://localhost:8001/api/ingest/rebuild
```

PostgreSQL is a separate dependency for user authentication. If Docker is
available and its images have been transferred/imported, run it with Docker
Compose before starting the backend:

```bat
docker compose up -d postgres
```

If Docker is unavailable, install PostgreSQL separately and create a database
named `spsd_bot` with user `postgres` and password `postgres`, or set the
database values in the root `.env` file. The local LLM gateway configured by
`LLM_BASE_URL` must also be reachable from the target PC.

### 6. Verify the services

- Backend health: `http://localhost:8001/api/health`
- Backend config: `http://localhost:8001/api/config`
- Frontend: `http://localhost:5173`

## Run the evaluation script

The repository includes an evaluation workflow that sends each query from your Excel/CSV file to the chat API, stores the model response, and compares it against the ground-truth response.

### Prerequisites

- The backend must be running at `http://localhost:8001/api/chat`
- If your input file is `.xlsx`, install Excel support:

```powershell
pip install openpyxl
```

### Example run

```powershell
python evaluation/run_evaluation.py --input evaluation/sample_input.csv --output evaluation/sample_output.csv
```

### Useful options

```powershell
python evaluation/run_evaluation.py `
  --input path/to/your_file.xlsx `
  --output path/to/results.xlsx `
  --query-column DETAILED_DESCRIPTION `
  --ground-truth-column RESOLUTION `
  --response-column my_model_response
```

If `--response-column` is not supplied, the script uses your current `LLM_MODEL` value and sanitizes it into a valid column name.

For more details, see [evaluation/README.md](evaluation/README.md).

## Docker

```powershell
Copy-Item .env.example .env
docker compose up --build
```

- Frontend: `http://localhost:3000`
- Backend: `http://localhost:8001`
- ChromaDB: `http://localhost:8000`

After containers are up, ingest data:

```powershell
curl -X POST http://localhost:8001/api/ingest/rebuild
```

## API endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/chat` | Ask a support question |
| POST | `/api/ingest/upload` | Upload CSV and rebuild vectors |
| POST | `/api/ingest/rebuild` | Rebuild from configured CSV path |
| GET | `/api/ingest/status` | Vector DB status |
| GET | `/api/health` | Health check |
| GET | `/api/config` | Public UI config |

## CSV format

Required columns:

- `DETAILED_DESCRIPTION`
- `RESOLUTION`

Sample file: `backend/data/queries.sample.csv`

## Notes

- The bot only answers when vector similarity is above `SIMILARITY_THRESHOLD`.
- Embedding model is downloaded during Docker build or via the local script.
- Tune `SIMILARITY_THRESHOLD` with your real data for best precision/recall.
=======
>>>>>>> 8fa8dac4fb4035cbf7077f79c530be58e2ccd536
# s_bot
sbot
