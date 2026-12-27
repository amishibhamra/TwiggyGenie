# Twiggy Genie - Technical Architecture

## 1. Design Goals

Twiggy Genie separates language understanding from commerce execution.

The language model interprets customer requests, while structured tools
and backend services perform validated business operations.

The system prioritizes:

- Local inference
- Authenticated tool execution
- Safety-aware recommendations
- Explicit confirmation for consequential actions
- Testability
- Modular services
- Observable tool execution

## 2. System Components

### Commerce API

FastAPI implements the restaurant, menu, cart, order, profile,
recommendation, review and surplus inventory interfaces.

SQLAlchemy provides database access.

SQLite supports the local demonstration environment.

### Recommendation Engine

The recommendation engine evaluates available dishes against customer
preferences and request constraints.

Relevant factors include:

- City and restaurant availability
- Dietary preference
- Allergens
- Budget
- Quantity
- Spice preference
- Cuisine
- Estimated delivery time
- Rating
- Historical taste preferences
- Eligible surplus discounts

Safety-related filtering is separated from preference-based ranking.

### Model Context Protocol Server

The MCP server exposes structured commerce tools through authenticated
Streamable HTTP transport.

It acts as the interface between agent reasoning and commerce operations.

Bearer authentication allows the commerce backend to associate tool
operations with the authenticated customer.

### Agent Layer

The Genie agent uses a locally running Qwen3-1.7B quantized model.

The agent layer combines:

- Structured intent extraction
- Constraint extraction
- Conversation state
- Deterministic routing
- Guardrails
- Authenticated MCP tool calls
- Backend-grounded response construction

The model is pretrained and runs locally through llama-cpp-python.

The agent does not depend on an external LLM API.

### Frontend

The React application provides:

- Registration and sign-in
- Demo account access
- Conversational food discovery
- Recommendation cards
- Live cart
- Order previews
- MCP tool traces
- Rescue marketplace
- Taste profile
- Order history
- Customer preferences

Server-Sent Events support structured chat and tool-event communication.

### Gateway

The unified FastAPI gateway serves the built frontend and routes requests
to the Commerce API, Chat API and MCP server.

The gateway provides a single entry point for the public demonstration.

## 3. Request Flow

```mermaid
sequenceDiagram
    participant User
    participant Web as React UI
    participant Agent as Genie Agent
    participant Model as Local Qwen
    participant MCP as MCP Server
    participant API as Commerce API
    participant DB as Database

    User->>Web: Natural language request
    Web->>Agent: Authenticated chat request
    Agent->>Model: Structured intent extraction
    Model-->>Agent: Parsed intent
    Agent->>Agent: Constraint and routing checks
    Agent->>MCP: Authenticated tool invocation
    MCP->>API: Commerce operation
    API->>DB: Retrieve or validate data
    DB-->>API: Database result
    API-->>MCP: Structured result
    MCP-->>Agent: Tool response
    Agent-->>Web: Response and tool trace
    Web-->>User: Recommendations or cart update
```

## 4. Order Safety

Order preview and order placement are separate operations.

```mermaid
flowchart TD
    A[Customer selects food] --> B[Validate item and cart]
    B --> C[Generate order preview]
    C --> D{Explicit confirmation}
    D -->|No| E[Do not place order]
    D -->|Yes| F[Revalidate cart and constraints]
    F --> G{Validation successful}
    G -->|No| H[Return warning or new preview]
    G -->|Yes| I[Place simulated order]
    I --> J[Order status simulator]
```

Cart versions and confirmation mechanisms reduce the risk of confirming
outdated checkout state.

The backend remains responsible for authoritative commerce validation.

## 5. Bonus Feature Design

### Surplus Food Rescue

The rescue subsystem stores simulated surplus offers and calculates
time-sensitive discounts.

Recommendation pricing, cart pricing and checkout checks incorporate
eligible rescue inventory.

Stock is finite and offer availability can expire.

### Taste Personalization

Dish reviews contribute to a customer taste profile.

Taste signals affect preference-based ranking but should not override
dietary, allergen or other safety constraints.

### Atomic Dish Replacement

The replacement subsystem supports proposing alternative cart items
before applying a requested swap.

Cart version checks and backend transaction handling protect against
stale or partially applied changes.

## 6. Security Boundaries

- Authentication at protected API and MCP endpoints
- Restricted tool allowlist
- Structured tool argument validation
- User-scoped commerce operations
- Explicit checkout confirmation
- Backend-side safety enforcement
- Untrusted external restaurant content treated as data
- Environment-based secret configuration
- Local model inference

These are application-level safeguards, not a claim of comprehensive
production security or formal verification.

## 7. Deployment Topology

| Service | Local Port |
|---|---:|
| Commerce API | 8080 |
| MCP server | 8081 |
| Chat API | 8082 |
| Frontend development server | 5173 |
| Unified gateway | 8090 |

The demonstration exposes the unified gateway through an HTTPS tunnel.

The local backend services are bound to the loopback interface.

AWS EC2 hosts five automatically restarting systemd services. The developer laptop is not required to remain online.

## 8. Evaluation and Trade-offs

The recorded 40-case benchmark achieved 87.5% task success with zero
observed constraint violations and zero external LLM API calls.

The compact quantized model reduces infrastructure requirements but
has limitations in complex language understanding.

The design deliberately prioritizes backend safety and explicit
confirmation over attempting to fulfil every ambiguous request.

Benchmark results are available in benchmarks/evaluation_summary.json.



## Conceptual Data Model

Users own profiles, addresses, carts and orders. Restaurants own dishes. Carts contain dish selections. Order previews enforce confirmation. Surplus offers and reviews support additional features.
