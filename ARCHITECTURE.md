# Architecture
```mermaid
flowchart LR
  U[React + Vite on Vercel] -->|REST and SSE| A[FastAPI on Render]
  X[External MCP client] -->|Streamable HTTP + bearer| M[/mcp/]
  A --> G[Genie agent] -->|user's token| M
  G --> L[Gemini LLM]
  M --> S[services.py: all rules]
  A --> S
  S --> D[(PostgreSQL)]
```
**Code:** `frontend/src` (UI), `main.py` (REST, auth, mounts), `services.py` (rules), `mcp_server.py` (tools), `agent.py` and `llm.py` (Genie).

**Database:** users (profile, cart_version) 1-N cart_items, confirmations, orders; 1-1 chat_states. restaurants 1-N dishes. Cart items point to dishes. Order items are a JSON snapshot. Tables are created at startup; there is no migration tool.

**Auth:** Argon2 password hash; 30-day JWT holding user id and token_version. Logout bumps the version. No endpoint accepts a user id.

**MCP:** stateless Streamable HTTP at `/mcp`; every request needs a bearer token. Tools: search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order, cancel_order.

**Agent:** code reads stated limits, the LLM picks tools, code overrides budget and allergen arguments. The LLM never sees place_order. It runs only when the next message after a preview is an explicit yes. The agent asks one question when essential information is missing (prompt rule).

**Confirmation:** random id, 5 minute expiry, bound to user and a hash of cart, prices, address, diet and allergens; single use by conditional update. Above Rs 2000 a second id is issued.

**Guardrails:** diet, allergens (unknown = excluded) and closed restaurants are checked at add, preview and place. Profile budget blocks preview unless max_total is approved. Restaurant descriptions are never returned to clients or the LLM.

**Streaming:** SSE sends tool calls live, then the reply after all checks, in pieces. Raw model tokens are not streamed.

**Evaluation:** scripts/evaluate.py drives /api/chat and checks cart contents against dishes.json and each intent's `expect`.

**Trade-offs:** one service is simple to deploy but scales as one; per-user chat locks assume one server process; a status simulator replaces real delivery events.

**Known limits:** no rate limiting; external MCP clients can approve on a user's behalf; keyword-based chat limits can miss phrasings; city must match the dataset.
