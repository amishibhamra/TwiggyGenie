# Twiggy Genie

### A Local-First, Safety-Aware Conversational Food Ordering Agent

Twiggy Genie is an intelligent food ordering platform that allows customers
to discover meals, manage carts, place orders and track deliveries through
natural language conversations.

The system combines a custom Commerce API, an authenticated MCP server,
a locally running language model, a recommendation engine and a React
web application.

All ordering and delivery operations use a simulated commerce environment.

## Highlights

- Local AI inference using Qwen3-1.7B with Q8 quantization
- No external LLM API dependency
- Authenticated MCP server with 15 tools
- Multi-turn conversational food ordering
- Dietary preference and allergen filtering
- Budget-aware and delivery-time-aware recommendations
- Explicit confirmation before order placement
- Live shopping cart and MCP tool execution traces
- Dynamic surplus food discounts
- Review-based taste personalization
- Conversational dish replacement
- Public HTTPS access through a unified gateway

## Architecture

```mermaid
flowchart TD
    U[User or External MCP Client] --> N[HTTPS Gateway]
    N --> F[React Frontend]
    N --> A[Genie Chat API]
    N --> M[MCP Server]
    N --> C[Commerce API]
    A --> O[Agent Orchestrator]
    O --> L[Local Qwen Model]
    O --> S[Safety Guardrails]
    S --> M
    M --> C
    C --> R[Recommendation Engine]
    C --> B[Cart and Order Services]
    C --> E[Food Rescue Engine]
    C --> T[Taste Personalization]
    R --> D[(Database)]
    B --> D
    E --> D
    T --> D
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for technical details.

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React, Vite, CSS |
| Backend | Python, FastAPI |
| Agent Model | Qwen3-1.7B-Q8_0 GGUF |
| Local Inference | llama.cpp, llama-cpp-python |
| Tool Protocol | Model Context Protocol |
| MCP Transport | Streamable HTTP |
| Database | SQLite, SQLAlchemy |
| Authentication | JWT |
| Password Security | Argon2 |
| Chat Streaming | Server-Sent Events |
| Testing | Pytest |
| Gateway | FastAPI |
| Public Connectivity | Ngrok HTTPS tunnel |

## Dataset

The project uses the supplied structured food-commerce dataset:

- 120 restaurants
- 3,000 dishes
- 6 cities
- 40 evaluation intents

The original restaurant and dish identifiers are preserved.

Dataset processing and validation scripts are included.

The evaluation intents are used for testing, not model training.

## Core Features

### Conversational Ordering

Customers can search for food, specify preferences, select recommendations,
modify quantities, review their cart, preview an order, confirm and
track simulated deliveries using natural language.

Example conversation:

1. Find spicy vegetarian food under 500 rupees without peanuts.
2. Add the first one.
3. Make it two.
4. Order it.
5. Yes.
6. Where is my food?

### Safety and Guardrails

The application uses structured intent extraction, authenticated tools,
backend validation and explicit confirmation mechanisms.

Safety-related mechanisms include:

- Saved dietary preference enforcement
- Allergen filtering
- Budget validation
- Restaurant availability checks
- Explicit order confirmation
- Additional confirmation for expensive orders
- Tool allowlisting
- Clarification for missing or ambiguous references
- Protection against untrusted restaurant content
- Cart version checks and checkout validation

These mechanisms reduce risk but are not a guarantee against every
possible unsafe or adversarial input.

## Bonus Features

### Twiggy Rescue

A simulated surplus food marketplace designed to demonstrate how
discounted meals could reduce restaurant food waste.

Features include:

- Time-sensitive discounts
- Limited surplus inventory
- Profile-aware filtering
- Discounted pricing
- Stock consumption during order placement

The inventory is simulated and does not represent real restaurant stock.

### Taste Personalization

Customers can review previously delivered dishes.

The application maintains a taste profile and uses historical preferences
to influence recommendation ranking while preserving safety constraints.

### Conversational Dish Replacement

Customers can request a replacement for an existing cart item.

For example:

    Swap it for something less spicy.

Replacement options are presented before a cart modification.

The swap implementation includes cart version checks, budget validation
and backend safety checks.

## MCP Tools

The authenticated MCP server exposes:

| Tool | Purpose |
|---|---|
| health_check | Service health |
| search_restaurants | Restaurant discovery |
| get_menu | Restaurant menu retrieval |
| recommend_food | Constraint-aware recommendations |
| add_to_cart | Add a dish |
| view_cart | Retrieve current cart |
| update_cart_item | Modify quantity |
| remove_cart_item | Remove a dish |
| swap_cart_item | Replace a cart item |
| clear_cart | Empty cart |
| preview_order | Review an order |
| place_order | Confirm and place an order |
| track_order | Retrieve order status |
| cancel_order | Cancel eligible orders |
| get_order_history | Retrieve previous orders |

MCP requests require a valid bearer token.

Unauthenticated requests return HTTP 401.

## Local Installation

The original development environment uses Windows, Python 3.12,
PowerShell, Node.js and npm.

### 1. Clone the repository

```powershell
git clone https://github.com/amishibhamra/TwiggyGenie.git
cd TwiggyGenie
```

### 2. Configure Python

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
python -m pip install -r requirements-local.txt
```

A compatible C++ build environment may be required when installing
llama-cpp-python from source.

The dependency lock reflects the Windows development environment.

### 3. Download the local model

Download Qwen3-1.7B-Q8_0.gguf from the official Qwen repository:

https://huggingface.co/Qwen/Qwen3-1.7B-GGUF

Using the Hugging Face CLI:

```powershell
hf download Qwen/Qwen3-1.7B-GGUF Qwen3-1.7B-Q8_0.gguf --local-dir models/pretrained
```

The expected model path is:

    models/pretrained/Qwen3-1.7B-Q8_0.gguf

The model weights are not committed to GitHub.

The application uses a pretrained model with local inference,
rather than training a language model from scratch.

### 4. Configure authentication

Generate a private JWT secret:

```powershell
$secret = python -c "import secrets; print(secrets.token_urlsafe(48))"

[Environment]::SetEnvironmentVariable("JWT_SECRET_KEY", $secret, "User")

$env:JWT_SECRET_KEY = $secret
```

Use the same secret for all relevant backend processes.

In each new backend terminal, load the configured secret:

```powershell
$env:JWT_SECRET_KEY = [Environment]::GetEnvironmentVariable("JWT_SECRET_KEY", "User")
```

Never commit production secrets or authentication tokens.

### 5. Initialize the database

For a fresh installation:

```powershell
python -m scripts.process_dataset

python -m backend.database.init_db

python -c "from backend.database.connection import Base, engine; from backend.database import models, bonus_models, rescue_models; Base.metadata.create_all(bind=engine)"

python -m backend.database.seed_db
```

Optional simulated rescue inventory:

```powershell
python -m scripts.seed_rescue --demo
```

Rescue offers are time-sensitive and may expire.

### 6. Build the frontend

```powershell
cd frontend
npm install
npm run build
cd ..
```

### 7. Start the services

Open separate PowerShell terminals from the project root.

Activate the Python virtual environment and load the configured
JWT secret in each Python service terminal.

Terminal 1 - Commerce API:

```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8080
```

Terminal 2 - MCP server:

```powershell
python -m backend.mcp_server.server
```

Terminal 3 - Chat API:

```powershell
python -m uvicorn backend.agent.web_api:app --host 127.0.0.1 --port 8082
```

Terminal 4 - Unified gateway:

```powershell
python -m uvicorn backend.gateway:app --host 127.0.0.1 --port 8090
```

Open:

http://127.0.0.1:8090

For frontend development, optionally run:

```powershell
cd frontend
npm run dev
```

## API Endpoints

| Endpoint | Purpose |
|---|---|
| /health | Gateway health |
| /api/health | Commerce health |
| /api/eval/token | Evaluation authentication |
| /api/chat | Conversational agent |
| /api/chat/stream | Streaming chat |
| /api/chat/cart | Cart state |
| /api/rescue/offers | Rescue marketplace |
| /api/reviews/taste-profile | Taste preferences |
| /mcp | Authenticated MCP endpoint |

Local Commerce API documentation:

http://127.0.0.1:8080/docs

## Evaluation

The supplied 40-case evaluation dataset was executed using the
project's evaluation harness.

| Metric | Baseline | Improved |
|---|---:|---:|
| Evaluation cases | 40 | 40 |
| Passed | 30 | 35 |
| Failed | 10 | 5 |
| Task success | 75% | 87.5% |
| Observed constraint violations | 0 | 0 |
| Execution errors | 0 | 0 |
| Average tool calls | 2.1 | 2.1 |
| Average response latency | 13.298s | 9.173s |
| External LLM API calls | 0 | 0 |
| External LLM API cost | $0 | $0 |

Task success improved by 12.5 percentage points.

Machine-readable results:

[Evaluation summary](benchmarks/evaluation_summary.json)

These results come from the project's evaluation harness and do
not represent an independent judge score.

The benchmark was recorded before the latest feature additions.

## Testing

Run backend regression tests:

```powershell
python -m pytest tests/ -q
```

Final backend regression testing passed all 200 tests in 46.17 seconds.

Authenticated MCP test:

```powershell
python scripts/test_mcp_connection.py
```

Local model test:

```powershell
python -m scripts.test_agent_model
```

Full evaluation:

```powershell
python -m scripts.evaluate_genie --limit 40
```

Terminal-based agent demo:

```powershell
python -m scripts.chat_genie
```

Run evaluations using simulated test accounts and inventory.

## Public Demo

Public website:

https://ned-centralistic-jacquelyn.ngrok-free.dev

Public MCP endpoint:

https://ned-centralistic-jacquelyn.ngrok-free.dev/mcp

Evaluation token endpoint:

https://ned-centralistic-jacquelyn.ngrok-free.dev/api/eval/token

Public connectivity testing verified:

- Successful gateway health response
- Successful evaluation authentication
- HTTP 401 for unauthenticated MCP requests
- Discovery of all 15 MCP tools
- Successful authenticated MCP health tool execution

The public demo runs on AWS EC2 with an HTTPS tunnel.

The application is independently hosted on AWS EC2.

## Limitations

- All commerce, delivery and surplus inventory operations are simulated.
- The compact local model can misinterpret ambiguous requests.
- Five evaluation cases did not pass the recorded benchmark.
- Recommendation availability depends on the dataset and constraints.
- CPU inference introduces response latency.
- The evaluation harness does not cover every possible safety scenario.
- Bonus features require additional end-to-end regression coverage.
- Availability depends on AWS credits and ngrok quotas.
- Production deployment would require additional operational hardening.

## Project Structure

    backend/
        agent/
        api/
        core/
        database/
        engine/
        mcp_server/
        services/
        gateway.py
        main.py

    frontend/
    data/
        raw/
        processed/
    benchmarks/
    models/
    scripts/
    tests/
    requirements-local.txt
    README.md
    ARCHITECTURE.md

## Author

Amishi Bhamra

Artificial Intelligence and Machine Learning

Indira Gandhi Delhi Technical University for Women

GitHub: https://github.com/amishibhamra


## Bonus: Time-Aware Meal Suggestions

Genie automatically adapts food discovery suggestions to Indian
local time using the Asia/Kolkata timezone.

The five meal periods are breakfast, lunch, evening snacks,
dinner and late-night cravings.

Suggestions initiate real requests through the existing Genie
agent and recommendation tools, preserving saved customer
preferences and backend safety checks.

The feature refreshes its meal period automatically and does not
require an external API.

Validation:
- 11 automated time-boundary tests passed.
- Frontend production build passed.

Run the tests:

    cd frontend
    node --test src/mealTiming.test.js



## AI Usage Log

ChatGPT assisted with coding guidance, implementation, debugging, testing, documentation and deployment. Runtime inference uses locally hosted Qwen3-1.7B without external paid LLM APIs.

## Cloud Deployment and Test Access

Five systemd services run on AWS with automatic startup and restart. Test users can sign up through the website or request an evaluation bearer token using POST /api/eval/token.
