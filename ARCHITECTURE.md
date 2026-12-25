Architecture
REST and SSE, JWT
Streamable HTTP + bearer
user's token
ADMIN_EMAIL only
React + Vite on Vercel
FastAPI on Render
External MCP client
mcp
Genie agent
Gemini LLM
services.py: all rules
role check
api/admin/stats
PostgreSQL on Neon

Code: frontend/src (UI), main.py (REST, auth, roles, admin stats, mounts), services.py (rules), mcp_server.py (tools), agent.py and llm.py (Genie), models.py (tables), scripts/ (dataset import, evaluation).

Frontend flow: hash routes (#dashboard, #admin, #chat, #restaurants, #menu/ID, #cart, #orders, #profile). After login the app calls /api/me: admins go to #admin, customers to #dashboard. Every request carries the bearer token; a 401 clears it and returns to login. Chat uses SSE. The theme is a data-theme attribute on <html> (orange default, ?theme=purple preview). Dish pictures come from dishArt.js (illustrated plate by dish name) or from public/dishes photos listed in index.json.

Backend flow: REST handlers call services.py inside a request-scoped session. Genie and external clients go through /mcp, which calls the same services, so web and MCP follow identical rules. On startup the app creates tables, starts the order simulator and, if there are no restaurants, loads the official dataset in the background.

Database: users (profile, cart_version) 1-N cart_items, confirmations, orders, login_events; 1-1 chat_states. restaurants 1-N dishes. Cart items point to dishes. Order items are a JSON snapshot (dish id, name, price, quantity). login_events (user, signup or login, time) feeds the admin charts. Tables are created at startup; there is no migration tool, so a new table appears on its own but a new column on an old table would not.

Auth and roles: Argon2 password hash; 30-day JWT holding user id and token_version. Logout bumps the version. No endpoint accepts a user id. Role is not stored: a user is admin when their email equals ADMIN_EMAIL. GET /api/me returns the role for the UI, but the real check is on the server: /api/admin/stats depends on admin_user, which answers 403 for everyone else (and 401 without a token). Hiding the Admin link in the UI is only cosmetic.

Admin dashboard: GET /api/admin/stats reads login events (last 7 days), orders, users and the dishes and restaurants behind each order. It returns counts, revenue, status split, top dishes and restaurants, city and cuisine split, orders per hour, diet split and the 8 latest orders (no emails). It is computed in Python on each request, which is fine for this data size. Charts are plain SVG in React, with no chart library.

MCP: stateless Streamable HTTP at /mcp; every request needs a bearer token. Tools: search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order, cancel_order.

Agent: code reads stated limits, the LLM picks tools, code overrides budget and allergen arguments and cleans search terms (Tanglish and Hinglish filler words removed, unknown cuisines dropped). The LLM never sees place_order. It runs only when the next message after a preview is an explicit yes. The agent asks one question when essential information is missing (prompt rule). llm.py retries temporary failures (503, network and SSL errors) three times.

Confirmation: random id, 5 minute expiry, bound to user and a hash of cart, prices, address, diet and allergens; single use by conditional update. Above Rs 2000 a second id is issued.

Guardrails: diet, allergens (unknown = excluded) and closed restaurants are checked at add, preview and place. Profile budget blocks preview unless max_total is approved. Restaurant descriptions are never returned to clients or the LLM.

Streaming: SSE sends tool calls live, then the reply after all checks, in pieces. Raw model tokens are not streamed.

Evaluation: scripts/evaluate.py drives /api/chat and checks cart contents against dishes.json and each intent's expect.

Deployment: Vercel (static frontend) -> Render (one FastAPI service, free plan) -> Neon (PostgreSQL). Secrets live only in the hosts' settings.

Trade-offs: one service is simple to deploy but scales as one; per-user chat locks assume one server process; a status simulator replaces real delivery events; the admin role comes from an environment variable instead of a database column, so there is no admin management screen but also no schema change; admin stats are computed per request instead of pre-aggregated; dish pictures are illustrated plates because the dataset has no photos.

Known limits: no rate limiting; external MCP clients can approve on a user's behalf; keyword-based chat limits can miss phrasings; city must match the dataset; the display name is derived from the email because there is no name column; login history starts when login_events was deployed; the free Render plan sleeps after idle time, so the first request can take about a minute.