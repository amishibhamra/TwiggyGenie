# Twiggy Genie web frontend

React + Vite, no external LLM or food API. The Vite development/preview proxy forwards
`/api/chat*` to port 8082 and other `/api*` requests to port 8080.

## Run on your existing Windows project

1. Extract the archive into D:\TwiggyGenie (it contains the frontend folder).
2. Keep Commerce API (8080), MCP (8081), and Genie Chat API (8082) running.
3. Open a new VS Code terminal:

```powershell
cd D:\TwiggyGenie\frontend
npm install
npm run dev
```

Open http://127.0.0.1:5173. Use the demo button for a fresh test account, or
register/login using the existing authentication API. If a registered account
has no address, open My profile and add a delivery address first. For simulated
testing, the city-center coordinate button supplies test coordinates.

## Verification

- Chat: search for spicy vegetarian food under 500 rupees without peanuts,
  add the first option, say "make it two", preview, and confirm only after reviewing.
- Tool calls and cart update during the event stream.
- My orders polls the commerce order lifecycle every eight seconds.
- Taste: wait for a delivered order, open Taste profile, submit a rating.
- Rescue: run `python -m scripts.seed_rescue --demo` at the project root if demo
  offers have expired; this creates simulated stock, not real leftovers.
- Build: `npm run build`.

## Boundaries

The agent sends completed response text plus streamed tool events, not token-by-token
generated text. Order tracking uses polling, not server push. The browser holds its
bearer token in sessionStorage; reload starts a new chat session. Real food photos
are not included since the dataset provides none. Rescue cards request a fresh
Genie search for the dish and price rather than silently adding a particular offer;
review the restaurant, price and final cart before confirming. No real payments or
deliveries occur. The exact registration and address request constraints must be
verified against the local API; HTTP validation messages are displayed.
